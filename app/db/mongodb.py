import datetime
import motor.motor_asyncio
from bson import ObjectId
from pytz import timezone
from app.core.config import settings
import mongomock

# Conexión a MongoDB
try:
    client = motor.motor_asyncio.AsyncIOMotorClient(settings.mongodb_uri, serverSelectionTimeoutMS=2000)
    print("✅ Conectado a MongoDB")
except:
    print("⚠️ Usando MongoDB en memoria (mock)")
    client = mongomock.MongoMockClient()

db = client.lumine

# Colecciones
users_collection = db.users
events_collection = db.events
conversations_collection = db.conversations
memory_collection = db.memory_episodes

# Helpers
def user_helper(user) -> dict:
    return {
        "id": str(user["_id"]),
        "email": user["email"],
        "full_name": user.get("full_name", ""),
        "preferences": user.get("preferences", {}),
    }

async def get_user_by_email(email: str):
    user = await users_collection.find_one({"email": email})
    if user:
        return user
    return None

async def get_user_by_id(user_id: str):
    user = await users_collection.find_one({"_id": ObjectId(user_id)})
    if user:
        return user
    return None

async def create_user(email: str, hashed_password: str, full_name: str = "", plan: str = "lumine_one"):
    user = {
        "email": email,
        "hashed_password": hashed_password,
        "full_name": full_name,
        "plan": plan,
        "plan_updated_at": datetime.datetime.now(datetime.timezone.utc),
        "usage": {
            "whisper_minutes_this_month": 0,
            "elevenlabs_minutes_this_month": 0
        },
        "preferences": {},
    }
    result = await users_collection.insert_one(user)
    user["_id"] = result.inserted_id
    return user

def event_helper(event) -> dict:
    return {
        "id": str(event["_id"]),
        "user_id": str(event["user_id"]),
        "title": event["title"],
        "description": event.get("description", ""),
        "start_datetime": event["start_datetime"].isoformat() if event.get("start_datetime") else None,
        "end_datetime": event["end_datetime"].isoformat() if event.get("end_datetime") else None,
        "all_day": event.get("all_day", False),
        "event_type": event.get("event_type", "event"),
        "priority": event.get("priority", "medium"),
        "location": event.get("location", ""),
        "metadata": event.get("metadata", {}),
        "created_by_lumine": event.get("created_by_lumine", False),
        "created_at": event["created_at"].isoformat() if event.get("created_at") else None,
    }


