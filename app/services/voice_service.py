# app/services/voice_service.py
import io
import base64
from openai import AsyncOpenAI
from elevenlabs import ElevenLabs
from app.core.config import settings

# ============================================================
# CLIENTES
# ============================================================

# OpenAI
openai_client = None
try:
    if settings.openai_api_key and settings.openai_api_key != "sk-...":
        openai_client = AsyncOpenAI(api_key=settings.openai_api_key)
        print("✅ OpenAI (Whisper + GPT) configurado")
except Exception as e:
    print(f"⚠️ OpenAI no disponible: {e}")

# Gemini
gemini_client = None
try:
    if settings.gemini_api_key:
        from google import genai as google_genai
        gemini_client = google_genai.Client(api_key=settings.gemini_api_key)
        print("✅ Gemini configurado (fallback)")
except Exception as e:
    print(f"⚠️ Gemini no disponible: {e}")

# ElevenLabs
elevenlabs_client = None
try:
    if settings.elevenlabs_api_key:
        elevenlabs_client = ElevenLabs(api_key=settings.elevenlabs_api_key)
        print(f"✅ ElevenLabs configurado (voz: {settings.lumineia_voice_id})")
except Exception as e:
    print(f"⚠️ ElevenLabs no disponible: {e}")

VOICE_ID = settings.lumineia_voice_id

# ============================================================
# ESTADO DE SERVICIOS
# ============================================================

_whisper_failed = False  # Para recordar si Whisper ya falló

def _is_openai_available():
    return openai_client is not None and not _whisper_failed

def _is_gemini_available():
    return gemini_client is not None

def _is_elevenlabs_available():
    return elevenlabs_client is not None

# ============================================================
# TRANSCRIPCIÓN
# ============================================================

async def transcribe_audio(audio_bytes: bytes) -> str:
    """Transcribe audio con Whisper. Si falla, marca como no disponible."""
    global _whisper_failed
    
    if _whisper_failed:
        raise Exception("Whisper desactivado por error previo")
    
    if not openai_client:
        raise Exception("OpenAI no configurado")
    
    audio_file = io.BytesIO(audio_bytes)
    audio_file.name = "audio.webm"
    
    try:
        transcript = await openai_client.audio.transcriptions.create(
            model="whisper-1",
            file=audio_file,
            language="es",
            response_format="text"
        )
        result = transcript.strip()
        print(f"✅ Whisper: '{result[:80]}...'")
        return result
    except Exception as e:
        error_msg = str(e).lower()
        if any(w in error_msg for w in ["insufficient_quota", "billing", "quota"]):
            print("❌ OpenAI sin créditos - Desactivando Whisper")
            _whisper_failed = True
        else:
            print(f"⚠️ Whisper error: {e}")
        raise

# ============================================================
# SÍNTESIS DE VOZ
# ============================================================

async def synthesize_speech(text: str) -> bytes:
    """Texto a voz con ElevenLabs"""
    if not elevenlabs_client:
        raise Exception("ElevenLabs no configurado")
    
    try:
        audio_gen = elevenlabs_client.text_to_speech.convert(
            voice_id=VOICE_ID,
            model_id="eleven_multilingual_v2",
            text=text,
            voice_settings={"stability": 0.5, "similarity_boost": 0.8, "style": 0.3}
        )
        
        audio_bytes = b""
        for chunk in audio_gen:
            if hasattr(chunk, '__iter__') and not isinstance(chunk, bytes):
                audio_bytes += bytes(chunk)
            else:
                audio_bytes += chunk
        
        print(f"✅ ElevenLabs: {len(audio_bytes)} bytes generados")
        return audio_bytes
    except Exception as e:
        print(f"❌ ElevenLabs error: {e}")
        raise

# ============================================================
# PROCESAMIENTO COMPLETO
# ============================================================

async def process_voice_message(
    user_id: str,
    audio_bytes: bytes,
    conversation_id: str = None
) -> dict:
    """Procesa mensaje de voz completo"""
    from app.services.nlp_service import process_user_message
    from app.services.memory_service import get_relevant_context, create_new_conversation, save_conversation_turn
    
    # 1. Transcribir
    transcription = ""
    try:
        transcription = await transcribe_audio(audio_bytes)
    except Exception as e:
        print(f"⚠️ Transcripción fallida: {e}")
        return {
            "text": "No pude entender el audio. ¿Podrías intentarlo de nuevo o escribirme por texto?",
            "transcription": "",
            "audio_base64": None,
            "conversation_id": conversation_id,
            "error": str(e)
        }
    
    if not transcription:
        return {
            "text": "No se detectó voz en el audio.",
            "transcription": "",
            "audio_base64": None,
            "conversation_id": conversation_id,
            "error": "Audio vacío"
        }
    
    # 2. Crear conversación
    if not conversation_id:
        conversation_id = await create_new_conversation(user_id)
    
    # 3. Contexto
    context = await get_relevant_context(user_id, conversation_id)
    
    # 4. Procesar con LLM (ya tiene fallback OpenAI → Gemini)
    print(f"🧠 Procesando: '{transcription[:80]}...'")
    response_text = await process_user_message(user_id, transcription, context, conversation_id)
    
    # 5. Guardar
    await save_conversation_turn(user_id, conversation_id, transcription, response_text)
    
    # 6. Sintetizar voz
    audio_base64 = None
    if _is_elevenlabs_available():
        try:
            audio_res = await synthesize_speech(response_text)
            audio_base64 = base64.b64encode(audio_res).decode('utf-8')
        except Exception as e:
            print(f"⚠️ Síntesis fallida: {e}")
    
    return {
        "text": response_text,
        "transcription": transcription,
        "audio_base64": audio_base64,
        "conversation_id": conversation_id,
        "error": None
    }


async def text_to_speech_only(text: str) -> str | None:
    """Texto a voz, retorna base64"""
    if not _is_elevenlabs_available():
        return None
    try:
        audio_bytes = await synthesize_speech(text)
        return base64.b64encode(audio_bytes).decode('utf-8')
    except:
        return None


