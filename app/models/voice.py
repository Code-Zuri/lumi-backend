# app/models/voice.py
from pydantic import BaseModel
from typing import Optional

class VoiceChatRequest(BaseModel):
    audio_base64: str  # Audio codificado en base64
    conversation_id: Optional[str] = None

class VoiceChatResponse(BaseModel):
    text: str
    transcription: str = ""
    audio_base64: Optional[str] = None  # Respuesta en audio base64 (MP3)
    conversation_id: Optional[str] = None
    error: Optional[str] = None

class TextToSpeechRequest(BaseModel):
    text: str
    conversation_id: Optional[str] = None


