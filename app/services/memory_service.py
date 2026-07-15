from bson import ObjectId
from app.db.mongodb import conversations_collection, memory_collection
from datetime import datetime, timezone

async def get_relevant_context(user_id: str, conversation_id: str) -> dict:
    # Obtener memoria a largo plazo (preferencias, hechos)
    memory_cursor = memory_collection.find({"user_id": user_id}).sort("created_at", -1).limit(5)
    memory_items = []
    async for item in memory_cursor:
        memory_items.append(item.get("content", ""))
    memory_summary = " ".join(memory_items) if memory_items else ""

    # Obtener últimos mensajes de la conversación actual
    conversation = await conversations_collection.find_one({"_id": ObjectId(conversation_id)})
    recent_messages = []
    if conversation and "messages" in conversation:
        recent_messages = conversation["messages"][-10:]  # últimos 10 mensajes
    
    return {
        "memory_summary": memory_summary,
        "recent_messages": recent_messages
    }

async def save_conversation_turn(user_id: str, conversation_id: str, user_msg: str, assistant_msg: str):
    turn = [
        {"role": "user", "content": user_msg, "timestamp": datetime.now(timezone.utc)},
        {"role": "assistant", "content": assistant_msg, "timestamp": datetime.now(timezone.utc)}
    ]
    await conversations_collection.update_one(
        {"_id": ObjectId(conversation_id)},
        {
            "$push": {"messages": {"$each": turn}},
            "$setOnInsert": {"user_id": user_id, "created_at": datetime.now(timezone.utc)}
        },
        upsert=True
    )

async def create_new_conversation(user_id: str) -> str:
    doc = {
        "user_id": user_id,
        "messages": [],
        "created_at": datetime.now(timezone.utc)
    }
    result = await conversations_collection.insert_one(doc)
    return str(result.inserted_id)

async def add_memory_episode(user_id: str, content: str):
    await memory_collection.insert_one({
        "user_id": user_id,
        "content": content,
        "created_at": datetime.now(timezone.utc)
    })


