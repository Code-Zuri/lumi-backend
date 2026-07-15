# app/services/usage_service.py
from datetime import datetime, timedelta, timezone
from bson import ObjectId
from app.db.mongodb import users_collection, events_collection, conversations_collection
from app.models.plan import PLANS, PlanType


async def get_user_usage(user_id: str) -> dict:
    """Obtiene el uso actual del usuario"""
    user = await users_collection.find_one({"_id": ObjectId(user_id)})
    if not user:
        return {}
    
    now = datetime.now(timezone.utc)
    start_of_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    
    # Contar eventos del mes
    events_count = await events_collection.count_documents({
        "user_id": ObjectId(user_id),
        "created_at": {"$gte": start_of_month}
    })
    
    # Contar conversaciones de hoy
    conversations_count = await conversations_collection.count_documents({
        "user_id": user_id,
        "created_at": {"$gte": start_of_day}
    })
    
    # Obtener uso de voz del documento del usuario
    usage = user.get("usage", {})
    
    return {
        "events_this_month": events_count,
        "max_events_per_month": PLANS[PlanType(user.get("plan", "lumine_one"))].limits["max_events_per_month"],
        "conversations_today": conversations_count,
        "max_conversations_per_day": PLANS[PlanType(user.get("plan", "lumine_one"))].limits["max_conversations_per_day"],
        "whisper_minutes_this_month": usage.get("whisper_minutes_this_month", 0),
        "elevenlabs_minutes_this_month": usage.get("elevenlabs_minutes_this_month", 0),
    }


async def check_limit(user_id: str, limit_type: str) -> bool:
    """Verifica si el usuario puede realizar una acción según su plan"""
    usage = await get_user_usage(user_id)
    
    if limit_type == "events":
        return usage["events_this_month"] < usage["max_events_per_month"]
    elif limit_type == "conversations":
        return usage["conversations_today"] < usage["max_conversations_per_day"]
    
    return True


async def increment_usage(user_id: str, limit_type: str, amount: float = 1.0):
    """Incrementa el contador de uso"""
    field = f"usage.{limit_type}_this_month" if limit_type in ["whisper", "elevenlabs"] else None
    
    if field:
        await users_collection.update_one(
            {"_id": ObjectId(user_id)},
            {"$inc": {field: amount}}
        )


async def reset_monthly_usage():
    """Resetea contadores mensuales (ejecutar con cron job el día 1 de cada mes)"""
    await users_collection.update_many(
        {},
        {"$set": {
            "usage.whisper_minutes_this_month": 0,
            "usage.elevenlabs_minutes_this_month": 0
        }}
    )


