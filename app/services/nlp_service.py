from openai import AsyncOpenAI
from google import genai as google_genai
from app.core.config import settings
from app.db.mongodb import events_collection, event_helper
from app.services.memory_service import add_memory_episode
from datetime import datetime, timedelta
from bson import ObjectId
import json
import re
import asyncio

# Cliente OpenAI
openai_client = None
if settings.openai_api_key and settings.openai_api_key != "sk-...":
    openai_client = AsyncOpenAI(api_key=settings.openai_api_key)

# Cliente Gemini (nueva API)
gemini_client = None
if settings.gemini_api_key:
    try:
        gemini_client = google_genai.Client(api_key=settings.gemini_api_key)
        print("✅ Gemini configurado correctamente")
    except Exception as e:
        print(f"⚠️ Error configurando Gemini: {e}")

SYSTEM_PROMPT_BASE = """Eres Lumine, un asistente personal. Tu función es analizar el mensaje del usuario y devolver ÚNICAMENTE un objeto JSON válido. No debes incluir texto adicional, explicaciones ni preguntas. SOLO JSON.

REGLAS ESTRICTAS:
1. Si el mensaje habla de crear, agendar, programar, añadir o reservar algo → responde con intent "create_event".
2. Si el mensaje pregunta sobre eventos, agenda, "qué tengo", "qué hay programado" → responde con intent "query_events".
3. Para cualquier otro tipo de mensaje (saludos, agradecimientos, preguntas generales) → responde con intent "chat".

FORMATO EXACTO para create_event:
{"intent": "create_event", "title": "título aquí", "description": "", "start_datetime": "2024-01-15T14:00:00", "end_datetime": "2024-01-15T15:00:00", "event_type": "event", "priority": "medium", "location": ""}

FORMATO EXACTO para query_events:
{"intent": "query_events", "query": "texto de la consulta", "date_range": {"start": "2024-01-15", "end": "2024-01-16"}}

FORMATO EXACTO para chat:
{"intent": "chat", "response": "tu respuesta conversacional aquí"}

FECHAS: Si el usuario no especifica fecha exacta, usa la fecha actual. Si no especifica hora, usa 09:00. Si no especifica duración, calcula 1 hora desde el inicio."""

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

async def call_openai(messages: list) -> str:
    """Llama a OpenAI y devuelve el texto de respuesta"""
    if not openai_client:
        raise Exception("OpenAI no configurado")
    
    # Serializar fechas en los mensajes
    messages = serialize_messages(messages)
    
    response = await openai_client.chat.completions.create(
        model="gpt-3.5-turbo",
        messages=messages,
        temperature=0.1,
        max_tokens=500,
    )
    return response.choices[0].message.content.strip()

async def call_gemini(system_prompt: str, user_message: str) -> str:
    """Llama a Gemini (nueva API) y devuelve el texto de respuesta"""
    if not gemini_client:
        raise Exception("Gemini no configurado")
    
    full_prompt = f"{system_prompt}\n\nUsuario: {user_message}\n\nResponde SOLO con el JSON:"
    
    # La nueva API de Gemini es síncrona, la ejecutamos en un thread
    loop = asyncio.get_event_loop()
    response = await loop.run_in_executor(
        None, 
        lambda: gemini_client.models.generate_content(
            model="gemini-2.0-flash",  # Modelo actualizado
            contents=full_prompt
        )
    )
    return response.text.strip()

async def call_ai_with_fallback(system_content: str, messages: list, user_message: str) -> str:
    """Intenta OpenAI primero, si falla usa Gemini"""
    
    # Intento 1: OpenAI
    if openai_client:
        try:
            print("🟢 Intentando con OpenAI...")
            full_messages = [{"role": "system", "content": system_content}] + messages
            result = await call_openai(full_messages)
            print("✅ OpenAI respondió correctamente")
            return result
        except Exception as e:
            print(f"⚠️ OpenAI falló: {e}")
    else:
        print("⚠️ OpenAI no está configurado")
    
    # Intento 2: Gemini (fallback)
    if gemini_client:
        try:
            print("🟡 Intentando con Gemini (fallback)...")
            result = await call_gemini(system_content, user_message)
            print("✅ Gemini respondió correctamente")
            return result
        except Exception as e:
            print(f"❌ Gemini también falló: {e}")
    
    raise Exception("Ningún servicio de IA disponible")

async def process_user_message(user_id: str, message: str, context: dict, conversation_id: str) -> str:
    # Construir el prompt del sistema
    memory_context = context.get("memory_summary", "")
    if memory_context:
        system_content = SYSTEM_PROMPT_BASE + f"\n\nContexto adicional del usuario:\n{memory_context}"
    else:
        system_content = SYSTEM_PROMPT_BASE

    # Fecha actual
    now = datetime.now()
    system_content += f"\n\nFecha y hora actual: {now.strftime('%Y-%m-%dT%H:%M:%S')}"

    # Construir historial de mensajes recientes
    recent_messages = context.get("recent_messages", [])
    recent_messages_list = []
    for msg in recent_messages[-5:]:
        # Asegurar que no haya objetos datetime en el historial
        clean_msg = {"role": msg.get("role", "user"), "content": str(msg.get("content", ""))}
        recent_messages_list.append(clean_msg)

    try:
        response_text = await call_ai_with_fallback(
            system_content, 
            recent_messages_list + [{"role": "user", "content": message}],
            message
        )
    except Exception as e:
        print(f"❌ Error fatal: {e}")
        return "Lo siento, todos mis servicios de IA están temporalmente fuera de servicio. Por favor intenta más tarde."

    # Limpiar respuesta
    response_text = response_text.strip()
    
    # Extraer JSON si viene en bloque de código
    json_match = re.search(r'```(?:json)?\s*(.*?)\s*```', response_text, re.DOTALL)
    if json_match:
        response_text = json_match.group(1)
    
    # Buscar el primer { y el último }
    if not response_text.startswith('{'):
        start_idx = response_text.find('{')
        end_idx = response_text.rfind('}')
        if start_idx != -1 and end_idx != -1:
            response_text = response_text[start_idx:end_idx+1]

    # Parsear JSON
    try:
        result_json = json.loads(response_text)
        intent = result_json.get("intent")
    except json.JSONDecodeError:
        print(f"No se pudo parsear JSON de: {response_text}")
        if len(response_text) > 0 and not response_text.startswith('{'):
            return response_text
        return "Lo siento, no entendí bien tu solicitud. ¿Podrías reformularla?"

    # Ejecutar según intención
    if intent == "create_event":
        return await handle_create_event(user_id, result_json)
    elif intent == "query_events":
        return await handle_query_events(user_id, result_json, message)
    elif intent == "chat":
        return result_json.get("response", "¡Hola! ¿En qué puedo ayudarte?")
    else:
        return "No reconozco esa acción. Puedo ayudarte a agendar eventos o consultar tu agenda."

async def handle_create_event(user_id: str, event_data: dict) -> str:
    if not event_data.get("title") or not event_data.get("start_datetime"):
        return "Necesito al menos un título y una fecha para agendar el evento."

    try:
        start = datetime.fromisoformat(event_data["start_datetime"])
        end = event_data.get("end_datetime")
        if end:
            end = datetime.fromisoformat(end)
        else:
            end = start + timedelta(hours=1)
    except (ValueError, TypeError) as e:
        print(f"Error parseando fecha: {e}")
        return "No entendí bien la fecha. ¿Puedes ser más específico?"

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
        "created_at": datetime.utcnow(),
    }

    try:
        await events_collection.insert_one(event)
        await add_memory_episode(user_id, f"Evento creado: {event['title']} el {start.strftime('%d/%m/%Y a las %H:%M')}")
        return f"✅ He agendado '{event['title']}' para el {start.strftime('%d/%m/%Y a las %H:%M')}."
    except Exception as e:
        print(f"Error guardando evento: {e}")
        return "Hubo un error al guardar el evento."

async def handle_query_events(user_id: str, query_data: dict, original_message: str) -> str:
    date_range = query_data.get("date_range", {})
    start_str = date_range.get("start")
    end_str = date_range.get("end")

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

    query = {
        "user_id": ObjectId(user_id),
        "start_datetime": {"$gte": start, "$lt": end}
    }

    cursor = events_collection.find(query).sort("start_datetime", 1)
    events = []
    async for e in cursor:
        events.append(event_helper(e))

    if not events:
        return "No tienes eventos programados en ese período."

    events_text = "\n".join([
        f"- {e['title']} ({e['start_datetime'][:16]}{' a ' + e['end_datetime'][:16] if e.get('end_datetime') else ''})"
        for e in events
    ])

    prompt = f"El usuario preguntó: '{original_message}'. Eventos:\n{events_text}\n\nResponde de manera clara y útil."
    
    try:
        # Usar el mismo sistema de fallback para consultas
        response_text = await call_ai_with_fallback(
            "Eres un asistente útil que responde preguntas sobre la agenda del usuario.",
            [{"role": "user", "content": prompt}],
            prompt
        )
        return response_text
    except Exception as e:
        print(f"Error consultando eventos: {e}")
        return f"Tus eventos:\n{events_text}"