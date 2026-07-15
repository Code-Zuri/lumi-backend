from pydantic import BaseModel

class ChatMessage(BaseModel):
    message: str
    conversation_id: str | None = None  # Para continuar una conversación existente


