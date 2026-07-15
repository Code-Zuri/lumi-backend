# app/services/nlp_service.py
from openai import AsyncOpenAI
from google import genai as google_genai
from app.core.config import settings
from app.db.mongodb import events_collection, event_helper
from app.services.memory_service import add_memory_episode
from datetime import datetime, timedelta
from bson import ObjectId
from datetime import datetime, timedelta, timezone
from sklearn.decomposition import PCA
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import silhouette_score, davies_bouldin_score, calinski_harabasz_score
from app.db.mongodb import events_collection
from app.models.plan import PLANS, PlanType
from google import genai as google_genai
import json
import re
import asyncio
import numpy as np

# ============================================================
# INICIALIZACIÓN DE CLIENTES
# ============================================================

# OpenAI
openai_client = None
if settings.openai_api_key and settings.openai_api_key != "sk-...":
    try:
        openai_client = AsyncOpenAI(api_key=settings.openai_api_key)
        print("✅ OpenAI (GPT-3.5-turbo) configurado")
    except Exception as e:
        print(f"⚠️ Error configurando OpenAI: {e}")

# Gemini (fallback gratuito)
gemini_client = None
if settings.gemini_api_key:
    try:
        gemini_client = google_genai.Client(api_key=settings.gemini_api_key)
        print("✅ Gemini (gemini-2.0-flash) configurado")
    except Exception as e:
        print(f"⚠️ Error configurando Gemini: {e}")

# Variable global para recordar si OpenAI ya falló por créditos
_openai_has_credits = True

# ============================================================
# SYSTEM PROMPT
# ============================================================

# app/services/nlp_service.py

SYSTEM_PROMPT_BASE = """Eres Lumine, una asistente personal inteligente, amigable y conversacional. Puedes hablar de cualquier tema: tecnología, ciencia, cultura, entretenimiento, consejos, etc. Responde siempre en español de forma natural y cálida.

TU FUNCIÓN PRINCIPAL: Además de conversar, puedes gestionar la agenda del usuario. Cuando detectes que el usuario quiere crear, agendar, programar o añadir un evento, tarea, reunión, cita o recordatorio, DEBES devolver un JSON para que el sistema lo registre.

REGLAS PARA DETECTAR CUÁNDO USAR JSON:

1. CREATE_EVENT: Si el usuario dice frases como "agenda...", "crea...", "programa...", "añade...", "recuérdame...", "apunta...", "tengo una cita...", "mañana tengo...", etc. → devuelve JSON con intent "create_event".

2. QUERY_EVENTS: Si el usuario pregunta "qué tengo...", "cuál es mi agenda...", "qué hay programado...", "mis eventos...", "mis tareas..." → devuelve JSON con intent "query_events".

3. CHAT: Para CUALQUIER otro mensaje (preguntas de cualquier tema, saludos, conversación casual, dudas, etc.) → devuelve JSON con intent "chat" y una respuesta natural. Sé conversacional, útil y variada. NO uses frases genéricas como "tu respuesta aquí". Genera respuestas reales.

EJEMPLOS de mensajes que son CHAT (respuesta libre):
- "Hola, ¿cómo estás?" → chat
- "¿Cuánto es 2+2?" → chat  
- "Dime un dato curioso" → chat
- "¿Quién ganó el mundial 2022?" → chat
- "Explícame qué es React" → chat
- "¿Cuál es la capital de Francia?" → chat
- "Dame un consejo para dormir mejor" → chat
- "¿Qué significa API?" → chat

EJEMPLOS de mensajes que son CREATE_EVENT:
- "Agenda reunión mañana 3pm" → create_event
- "Crea una tarea de comprar leche" → create_event
- "Tengo cita con el doctor el viernes" → create_event
- "Recuérdame llamar a mamá el sábado" → create_event

FORMATO JSON EXACTO para create_event:
{"intent": "create_event", "title": "título descriptivo", "description": "detalles adicionales", "start_datetime": "2026-07-10T14:00:00", "end_datetime": "2026-07-10T15:00:00", "event_type": "event", "priority": "medium", "location": ""}

FORMATO JSON EXACTO para query_events:
{"intent": "query_events", "query": "texto de la consulta del usuario", "date_range": {"start": "2026-07-09", "end": "2026-07-10"}}

FORMATO JSON EXACTO para chat:
{"intent": "chat", "response": "Tu respuesta conversacional real aquí"}

IMPORTANTE SOBRE FECHAS:
- La fecha actual es {current_date}.
- Si el usuario dice "mañana", calcula la fecha correcta.
- Si dice "el lunes", calcula el próximo lunes.
- Si no especifica hora, usa 09:00 AM.
- Si no especifica duración, asume 1 hora.

Para respuestas de chat:
- Responde en español natural y variado.
- Puedes dar opiniones, datos curiosos, explicaciones, consejos.
- Si no sabes algo, dilo honestamente.
- Mantén un tono amigable y cálido.
- NO uses placeholders como "tu respuesta aquí".
- Genera SIEMPRE una respuesta real y contextual."""


async def process_user_message(user_id: str, message: str, context: dict, conversation_id: str) -> str:
    # Construir prompt del sistema con memoria contextual
    memory_context = context.get("memory_summary", "")
    now = datetime.now()
    current_date = now.strftime('%Y-%m-%d')
    
    # Inyectar fecha actual en el prompt
    system_content = SYSTEM_PROMPT_BASE.replace("{current_date}", current_date)
    
    if memory_context:
        system_content += f"\n\nContexto adicional del usuario:\n{memory_context}"
    
    system_content += f"\n\nFecha y hora exacta actual: {now.strftime('%Y-%m-%dT%H:%M:%S')} (día {now.strftime('%A')})"

    # Construir historial de mensajes recientes
    recent_messages = context.get("recent_messages", [])
    recent_messages_list = []
    for msg in recent_messages[-5:]:
        clean_msg = {
            "role": msg.get("role", "user"),
            "content": str(msg.get("content", ""))
        }
        recent_messages_list.append(clean_msg)

    # Llamar al LLM con fallback
    try:
        response_text = await call_ai_with_fallback(
            system_content,
            recent_messages_list + [{"role": "user", "content": message}],
            message
        )
    except Exception as e:
        print(f"❌ Error fatal: {e}")
        return "Lo siento, tuve un problema técnico. ¿Podrías intentarlo de nuevo?"

    # Limpiar respuesta
    response_text = response_text.strip()

    # Extraer JSON si viene envuelto en bloque de código markdown
    json_match = re.search(r'```(?:json)?\s*(.*?)\s*```', response_text, re.DOTALL)
    if json_match:
        response_text = json_match.group(1)

    # Si no empieza con '{', buscar el primer { y último }
    if not response_text.startswith('{'):
        start_idx = response_text.find('{')
        end_idx = response_text.rfind('}')
        if start_idx != -1 and end_idx != -1:
            response_text = response_text[start_idx:end_idx + 1]

    # Intentar parsear JSON
    try:
        result_json = json.loads(response_text)
        intent = result_json.get("intent")
    except json.JSONDecodeError:
        print(f"No se pudo parsear JSON de: {response_text[:200]}")
        # Si es texto conversacional válido, devolverlo directamente
        if len(response_text) > 0 and not response_text.startswith('{'):
            return response_text
        return "Lo siento, no entendí bien tu solicitud. ¿Podrías reformularla?"

    # Ejecutar según la intención detectada
    if intent == "create_event":
        return await handle_create_event(user_id, result_json)
    elif intent == "query_events":
        return await handle_query_events(user_id, result_json, message)
    elif intent == "chat":
        respuesta = result_json.get("response", "")
        # Si la respuesta es un placeholder genérico, generar una respuesta por defecto
        if not respuesta or "tu respuesta" in respuesta.lower() or "respuesta aquí" in respuesta.lower():
            return f"¡Hola! Soy Lumine. Veo que me has dicho: '{message}'. ¿En qué puedo ayudarte? Puedo agendar eventos, tareas o simplemente conversar contigo."
        return respuesta
    else:
        # Si no hay intent reconocido pero hay texto, devolverlo
        return response_text
# ============================================================
# FUNCIONES AUXILIARES
# ============================================================

def serialize_messages(messages: list) -> list:
    """Convierte objetos datetime a strings en los mensajes"""
    serialized = []
    for msg in messages:
        if isinstance(msg, dict):
            new_msg = {}
            for k, v in msg.items():
                if isinstance(v, datetime):
                    new_msg[k] = v.isoformat()
                else:
                    new_msg[k] = v
            serialized.append(new_msg)
        else:
            serialized.append(msg)
    return serialized


def get_available_services() -> dict:
    """Devuelve qué servicios están disponibles"""
    return {
        "openai": openai_client is not None and _openai_has_credits,
        "gemini": gemini_client is not None,
        "active": "gemini" if not _openai_has_credits else ("openai" if openai_client else "gemini")
    }

# ============================================================
# LLAMADAS A MODELOS
# ============================================================

async def call_openai(messages: list) -> str:
    """Llama a OpenAI (GPT-3.5-turbo) y devuelve el texto de respuesta"""
    if not openai_client:
        raise Exception("OpenAI no configurado")
    
    messages = serialize_messages(messages)
    
    response = await openai_client.chat.completions.create(
        model="gpt-3.5-turbo",
        messages=messages,
        temperature=0.1,
        max_tokens=500,
    )
    return response.choices[0].message.content.strip()


async def call_gemini(system_prompt: str, user_message: str) -> str:
    """Llama a Gemini (gemini-2.0-flash) y devuelve el texto de respuesta"""
    if not gemini_client:
        raise Exception("Gemini no configurado")
    
    full_prompt = f"{system_prompt}\n\nUsuario: {user_message}\n\nResponde SOLO con el JSON:"
    
    loop = asyncio.get_event_loop()
    response = await loop.run_in_executor(
        None,
        lambda: gemini_client.models.generate_content(
            model="gemini-2.0-flash",
            contents=full_prompt
        )
    )
    return response.text.strip()

# ============================================================
# FALLBACK AUTOMÁTICO
# ============================================================

async def call_ai_with_fallback(system_content: str, messages: list, user_message: str) -> str:
    """
    Intenta OpenAI primero.
    Si falla por créditos agotados → desactiva OpenAI y usa Gemini.
    Si falla por otro error → intenta Gemini.
    Si ambos fallan → lanza excepción.
    """
    global _openai_has_credits, openai_client
    
    # Intento 1: OpenAI (solo si tiene créditos)
    if _openai_has_credits and openai_client:
        try:
            print("🟢 Intentando con OpenAI (GPT-3.5-turbo)...")
            full_messages = [{"role": "system", "content": system_content}] + messages
            result = await call_openai(full_messages)
            print("✅ OpenAI respondió correctamente")
            return result
        except Exception as e:
            error_msg = str(e).lower()
            # Detectar errores de créditos agotados
            if any(word in error_msg for word in [
                "insufficient_quota", "billing", "quota exceeded",
                "exceeded your current quota", "rate limit"
            ]):
                print("❌ OpenAI sin créditos - Desactivando OpenAI definitivamente en esta sesión")
                _openai_has_credits = False
                openai_client = None
            else:
                print(f"⚠️ OpenAI falló (error temporal): {e}")
    elif not _openai_has_credits:
        print("ℹ️ OpenAI desactivado (sin créditos) - Usando Gemini directamente")
    else:
        print("⚠️ OpenAI no configurado")
    
    # Intento 2: Gemini (fallback)
    if gemini_client:
        try:
            print("🟡 Usando Gemini (gemini-2.0-flash)...")
            result = await call_gemini(system_content, user_message)
            print("✅ Gemini respondió correctamente")
            return result
        except Exception as e:
            print(f"❌ Gemini también falló: {e}")
    
    raise Exception("Ningún servicio de IA disponible")

# ============================================================
# PROCESAMIENTO PRINCIPAL
# ============================================================

async def process_user_message(user_id: str, message: str, context: dict, conversation_id: str) -> str:
    """
    Procesa un mensaje del usuario:
    1. Construye el prompt con contexto y memoria
    2. Llama al LLM con fallback automático
    3. Parsea la respuesta JSON
    4. Ejecuta la acción (crear evento, consultar, chatear)
    """
    # Construir prompt del sistema con memoria contextual
    memory_context = context.get("memory_summary", "")
    if memory_context:
        system_content = SYSTEM_PROMPT_BASE + f"\n\nContexto adicional del usuario:\n{memory_context}"
    else:
        system_content = SYSTEM_PROMPT_BASE

    # Agregar fecha actual para que el modelo pueda calcular "mañana", "viernes", etc.
    now = datetime.now()
    system_content += f"\n\nFecha y hora actual: {now.strftime('%Y-%m-%dT%H:%M:%S')}"

    # Construir historial de mensajes recientes
    recent_messages = context.get("recent_messages", [])
    recent_messages_list = []
    for msg in recent_messages[-5:]:
        clean_msg = {
            "role": msg.get("role", "user"),
            "content": str(msg.get("content", ""))
        }
        recent_messages_list.append(clean_msg)

    # Llamar al LLM con fallback
    try:
        response_text = await call_ai_with_fallback(
            system_content,
            recent_messages_list + [{"role": "user", "content": message}],
            message
        )
    except Exception as e:
        print(f"❌ Error fatal - Ningún servicio disponible: {e}")
        return "Lo siento, todos mis servicios de IA están temporalmente fuera de servicio. Por favor intenta más tarde."

    # Limpiar respuesta
    response_text = response_text.strip()

    # Extraer JSON si viene envuelto en bloque de código markdown
    json_match = re.search(r'```(?:json)?\s*(.*?)\s*```', response_text, re.DOTALL)
    if json_match:
        response_text = json_match.group(1)

    # Si no empieza con '{', buscar el primer { y último }
    if not response_text.startswith('{'):
        start_idx = response_text.find('{')
        end_idx = response_text.rfind('}')
        if start_idx != -1 and end_idx != -1:
            response_text = response_text[start_idx:end_idx + 1]

    # Intentar parsear JSON
    try:
        result_json = json.loads(response_text)
        intent = result_json.get("intent")
    except json.JSONDecodeError:
        print(f"No se pudo parsear JSON de: {response_text}")
        # Si es texto conversacional válido, devolverlo directamente
        if len(response_text) > 0 and not response_text.startswith('{'):
            return response_text
        return "Lo siento, no entendí bien tu solicitud. ¿Podrías reformularla?"

    # Ejecutar según la intención detectada
    if intent == "create_event":
        return await handle_create_event(user_id, result_json)
    elif intent == "query_events":
        return await handle_query_events(user_id, result_json, message)
    elif intent == "chat":
        return result_json.get("response", "¡Hola! ¿En qué puedo ayudarte?")
    else:
        return "No reconozco esa acción. Puedo ayudarte a agendar eventos o consultar tu agenda."

# ============================================================
# MANEJADORES DE INTENCIONES
# ============================================================

async def handle_create_event(user_id: str, event_data: dict) -> str:
    """Crea un evento en la base de datos a partir del JSON del LLM"""
    # Validar datos mínimos
    if not event_data.get("title") or not event_data.get("start_datetime"):
        return "Necesito al menos un título y una fecha para agendar el evento. ¿Puedes darme más detalles?"

    # Parsear fechas
    try:
        start = datetime.fromisoformat(event_data["start_datetime"])
        end = event_data.get("end_datetime")
        if end:
            end = datetime.fromisoformat(end)
        else:
            end = start + timedelta(hours=1)
    except (ValueError, TypeError) as e:
        print(f"Error parseando fecha: {e}")
        return "No entendí bien la fecha. ¿Puedes ser más específico? Por ejemplo: 'mañana a las 3 PM'"

    # Construir documento para MongoDB
    event = {
        "user_id": ObjectId(user_id),
        "title": event_data["title"],
        "description": event_data.get("description", ""),
        "start_datetime": start,
        "end_datetime": end,
        "all_day": False,
        "event_type": event_data.get("event_type", "event"),
        "priority": event_data.get("priority", "medium"),
        "location": event_data.get("location", ""),
        "metadata": {},
        "created_by_lumine": True,
        "created_at": datetime.now(timezone.utc),
    }

    # Guardar en MongoDB
    try:
        await events_collection.insert_one(event)
        # Registrar en memoria
        await add_memory_episode(
            user_id,
            f"Evento creado: {event['title']} el {start.strftime('%d/%m/%Y a las %H:%M')}"
        )
        return f"✅ He agendado '{event['title']}' para el {start.strftime('%d/%m/%Y a las %H:%M')}."
    except Exception as e:
        print(f"Error guardando evento: {e}")
        return "Hubo un error al guardar el evento. Por favor intenta de nuevo."


async def handle_query_events(user_id: str, query_data: dict, original_message: str) -> str:
    """Consulta los eventos del usuario en un rango de fechas"""
    # Extraer rango de fechas
    date_range = query_data.get("date_range", {})
    start_str = date_range.get("start")
    end_str = date_range.get("end")

    # Si no se especifica, usar hoy
    if not start_str:
        today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        start = today
        end = today + timedelta(days=1)
    else:
        try:
            start = datetime.fromisoformat(start_str)
            end = datetime.fromisoformat(end_str) if end_str else start + timedelta(days=1)
        except ValueError:
            today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
            start = today
            end = today + timedelta(days=1)

    # Buscar eventos en MongoDB
    query = {
        "user_id": ObjectId(user_id),
        "start_datetime": {"$gte": start, "$lt": end}
    }

    cursor = events_collection.find(query).sort("start_datetime", 1)
    events = []
    async for e in cursor:
        events.append(event_helper(e))

    # Si no hay eventos
    if not events:
        return "No tienes eventos programados en ese período."

    # Formatear eventos para el prompt
    events_text = "\n".join([
        f"- {e['title']} ({e['start_datetime'][:16]}{' a ' + e['end_datetime'][:16] if e.get('end_datetime') else ''})"
        for e in events
    ])

    # Usar LLM para generar respuesta natural
    prompt = f"El usuario preguntó: '{original_message}'. Eventos:\n{events_text}\n\nResponde de manera clara, útil y amigable."

    try:
        response_text = await call_ai_with_fallback(
            "Eres un asistente útil que responde preguntas sobre la agenda del usuario de forma clara y amigable.",
            [{"role": "user", "content": prompt}],
            prompt
        )
        return response_text
    except Exception as e:
        print(f"Error consultando eventos con IA: {e}")
        return f"Tus eventos:\n{events_text}"

