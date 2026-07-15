# app/routers/voice.py
import base64
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from fastapi.responses import Response
from app.core.dependencies import get_current_user
from app.models.voice import VoiceChatRequest, VoiceChatResponse, TextToSpeechRequest
from app.services.voice_service import process_voice_message, text_to_speech_only

router = APIRouter()


@router.post("/voice", response_model=VoiceChatResponse)
async def voice_chat(
    payload: VoiceChatRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Chat por voz completo.
    Recibe audio base64 → transcribe → procesa con IA → sintetiza respuesta.
    """
    user_id = str(current_user["_id"])
    
    if not payload.audio_base64:
        raise HTTPException(status_code=400, detail="Audio requerido")
    
    try:
        # Decodificar audio
        audio_bytes = base64.b64decode(payload.audio_base64)
    except Exception:
        raise HTTPException(status_code=400, detail="Audio base64 inválido")
    
    # Procesar mensaje de voz
    result = await process_voice_message(
        user_id=user_id,
        audio_bytes=audio_bytes,
        conversation_id=payload.conversation_id
    )
    
    return VoiceChatResponse(
        text=result["text"],
        transcription=result.get("transcription", ""),
        audio_base64=result.get("audio_base64"),
        conversation_id=result.get("conversation_id"),
        error=result.get("error")
    )


@router.post("/voice/upload")
async def voice_chat_upload(
    audio: UploadFile = File(...),
    conversation_id: str = Form(None),
    current_user: dict = Depends(get_current_user)
):
    """
    Chat por voz usando upload de archivo (alternativa a base64).
    Útil para archivos de audio grandes.
    """
    user_id = str(current_user["_id"])
    
    # Leer archivo de audio
    audio_bytes = await audio.read()
    
    if len(audio_bytes) == 0:
        raise HTTPException(status_code=400, detail="Audio vacío")
    
    # Procesar
    result = await process_voice_message(
        user_id=user_id,
        audio_bytes=audio_bytes,
        conversation_id=conversation_id
    )
    
    return VoiceChatResponse(
        text=result["text"],
        transcription=result.get("transcription", ""),
        audio_base64=result.get("audio_base64"),
        conversation_id=result.get("conversation_id"),
        error=result.get("error")
    )


@router.post("/tts")
async def text_to_speech(
    payload: TextToSpeechRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Convierte texto a voz.
    Útil para escuchar respuestas del chat de texto.
    """
    audio_base64 = await text_to_speech_only(payload.text)
    
    if not audio_base64:
        raise HTTPException(status_code=500, detail="Error al sintetizar voz")
    
    return {
        "audio_base64": audio_base64,
        "conversation_id": payload.conversation_id
    }


@router.get("/voice/preview")
async def voice_preview():
    """
    Endpoint de prueba para escuchar una muestra de voz.
    """
    sample_text = "Hola, soy Lumine, tu asistente personal. ¿En qué puedo ayudarte hoy?"
    
    try:
        from app.services.voice_service import synthesize_speech
        audio_bytes = await synthesize_speech(sample_text)
        return Response(
            content=audio_bytes,
            media_type="audio/mpeg",
            headers={"Content-Disposition": "inline; filename=lumine_sample.mp3"}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


