from fastapi import APIRouter, Depends, HTTPException
from app.core.dependencies import get_current_user
from app.models.chat import ChatMessage
from app.services.nlp_service import process_user_message
from app.services.memory_service import get_relevant_context, save_conversation_turn, create_new_conversation
from bson import ObjectId

router = APIRouter()

@router.post("/")
async def chat(
    payload: ChatMessage,
    current_user: dict = Depends(get_current_user)
):
    user_id = str(current_user["_id"])
    message = payload.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="Mensaje vacío")

    # Obtener o crear conversation_id
    conversation_id = payload.conversation_id
    if not conversation_id:
        conversation_id = await create_new_conversation(user_id)
    
    # Recuperar contexto de memoria y conversación reciente
    context = await get_relevant_context(user_id, conversation_id)
    
    # Procesar con NLP/LLM
    lumine_response = await process_user_message(user_id, message, context, conversation_id)
    
    # Guardar la interacción
    await save_conversation_turn(user_id, conversation_id, message, lumine_response)
    
    return {
        "response": lumine_response,
        "conversation_id": conversation_id
    }


