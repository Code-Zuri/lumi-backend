# app/db/mongodb.py
import datetime
import motor.motor_asyncio
from bson import ObjectId
from app.core.config import settings

# Conexión a MongoDB Atlas
try:
    client = motor.motor_asyncio.AsyncIOMotorClient(
        settings.mongodb_uri, 
        serverSelectionTimeoutMS=5000
    )
    # Verificar conexión
    client.server_info()
    print("✅ Conectado a MongoDB Atlas")
except Exception as e:
    print(f"❌ Error conectando a MongoDB: {e}")
    raise e

db = client.lumine

# ============================================================
# COLECCIONES
# ============================================================
users_collection = db.users
events_collection = db.events
conversations_collection = db.conversations
memory_collection = db.memory_episodes
analytics_collection = db.analytics  # Nueva colección para analíticas

# ============================================================
# HELPERS DE USUARIO
# ============================================================

def user_helper(user: dict) -> dict:
    return {
        "id": str(user["_id"]),
        "email": user["email"],
        "full_name": user.get("full_name", ""),
        "role": user.get("role", "user"),  # ← NUEVO
        "birth_date": user.get("birth_date"),
        "age": user.get("age"),
        "gender": user.get("gender"),
        "profile_picture": user.get("profile_picture"),
        "phone": user.get("phone"),
        "timezone": user.get("timezone", "UTC"),
        "plan": user.get("plan", "lumine_one"),
        "plan_updated_at": user["plan_updated_at"].isoformat() if user.get("plan_updated_at") else None,
        "preferences": user.get("preferences", {}),
        "usage": user.get("usage", {}),
        "created_at": user["created_at"].isoformat() if user.get("created_at") else None,
        "last_login": user["last_login"].isoformat() if user.get("last_login") else None,
    }

def user_analytics_helper(user: dict) -> dict:
    """Datos de usuario para analíticas (sin info sensible)"""
    return {
        "id": str(user["_id"]),
        "age": user.get("age"),
        "gender": user.get("gender"),
        "timezone": user.get("timezone", "UTC"),
        "plan": user.get("plan", "lumine_one"),
        "created_at": user.get("created_at"),
        "total_events": user.get("total_events", 0),
        "total_conversations": user.get("total_conversations", 0),
    }

# ============================================================
# HELPERS DE EVENTOS
# ============================================================

def event_helper(event: dict) -> dict:
    """Convierte evento MongoDB a diccionario JSON seguro"""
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
        "category": event.get("category"),          # Categoría asignada por ML
        "tags": event.get("tags", []),              # Tags del evento
        "metadata": event.get("metadata", {}),
        "created_by_lumine": event.get("created_by_lumine", False),
        "created_at": event["created_at"].isoformat() if event.get("created_at") else None,
        "updated_at": event["updated_at"].isoformat() if event.get("updated_at") else None,
    }

# ============================================================
# OPERACIONES DE USUARIO
# ============================================================

async def get_user_by_email(email: str) -> dict | None:
    """Busca usuario por email"""
    return await users_collection.find_one({"email": email})

async def get_user_by_id(user_id: str) -> dict | None:
    """Busca usuario por ID"""
    try:
        return await users_collection.find_one({"_id": ObjectId(user_id)})
    except:
        return None

async def create_user(
    email: str,
    hashed_password: str,
    full_name: str = "",
    plan: str = "lumine_one",
    birth_date: str = None,
    gender: str = None,
    profile_picture: str = None,
    phone: str = None,
    timezone: str = "UTC",
    role: str = "user"  # ← NUEVO
) -> dict:
    """Crea un nuevo usuario con perfil completo"""
    
    # Calcular edad si hay fecha de nacimiento
    age = None
    if birth_date:
        try:
            birth = datetime.datetime.strptime(birth_date, "%Y-%m-%d")
            today = datetime.datetime.now(datetime.timezone.utc)
            age = today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))
        except:
            pass
    
    now = datetime.datetime.now(datetime.timezone.utc)
    
    user = {
        "email": email,
        "hashed_password": hashed_password,
        "role": role,
        "full_name": full_name,
        "birth_date": birth_date,
        "age": age,
        "gender": gender,
        "profile_picture": profile_picture,
        "phone": phone,
        "timezone": timezone,
        "plan": plan,
        "plan_updated_at": now,
        "preferences": {
            "language": "es",
            "notifications_enabled": True,
            "dark_mode": True,
            "voice_enabled": False,
        },
        "usage": {
            "whisper_minutes_this_month": 0,
            "elevenlabs_minutes_this_month": 0,
            "total_events": 0,
            "total_conversations": 0,
        },
        "created_at": now,
        "last_login": now,
    }
    
    result = await users_collection.insert_one(user)
    user["_id"] = result.inserted_id
    return user

async def update_user_profile(user_id: str, updates: dict) -> dict | None:
    """Actualiza el perfil del usuario"""
    updates["updated_at"] = datetime.datetime.now(datetime.timezone.utc)
    
    # Recalcular edad si cambia birth_date
    if "birth_date" in updates and updates["birth_date"]:
        try:
            birth = datetime.datetime.strptime(updates["birth_date"], "%Y-%m-%d")
            today = datetime.datetime.now(datetime.timezone.utc)
            updates["age"] = today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))
        except:
            pass
    
    await users_collection.update_one(
        {"_id": ObjectId(user_id)},
        {"$set": updates}
    )
    return await get_user_by_id(user_id)

async def increment_user_stats(user_id: str, stat: str, amount: int = 1):
    """Incrementa estadísticas del usuario (eventos, conversaciones)"""
    await users_collection.update_one(
        {"_id": ObjectId(user_id)},
        {"$inc": {f"usage.{stat}": amount}}
    )

async def update_last_login(user_id: str):
    """Actualiza la fecha de último login"""
    await users_collection.update_one(
        {"_id": ObjectId(user_id)},
        {"$set": {"last_login": datetime.datetime.now(datetime.timezone.utc)}}
    )

# ============================================================
# OPERACIONES DE ANALÍTICAS
# ============================================================

async def get_users_for_analytics(
    min_age: int = None,
    max_age: int = None,
    gender: str = None,
    plan: str = None,
    days_active: int = 30
) -> list:
    """Obtiene usuarios para análisis segmentado"""
    query = {}
    
    if min_age is not None:
        query["age"] = {"$gte": min_age}
    if max_age is not None:
        query.setdefault("age", {})["$lte"] = max_age
    if gender:
        query["gender"] = gender
    if plan:
        query["plan"] = plan
    
    # Solo usuarios activos en los últimos X días
    cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days_active)
    query["last_login"] = {"$gte": cutoff}
    
    cursor = users_collection.find(query)
    users = []
    async for user in cursor:
        users.append(user_analytics_helper(user))
    return users

async def save_analytics_snapshot(user_id: str, analytics_data: dict):
    """Guarda una instantánea de analíticas para historial"""
    doc = {
        "user_id": user_id,
        "created_at": datetime.datetime.now(datetime.timezone.utc),
        "data": analytics_data,
    }
    await analytics_collection.insert_one(doc)

async def get_analytics_history(user_id: str, days: int = 90) -> list:
    """Obtiene historial de analíticas del usuario"""
    cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)
    cursor = analytics_collection.find({
        "user_id": user_id,
        "created_at": {"$gte": cutoff}
    }).sort("created_at", -1)
    
    history = []
    async for doc in cursor:
        history.append({
            "id": str(doc["_id"]),
            "created_at": doc["created_at"].isoformat(),
            "data": doc["data"],
        })
    return history

# ============================================================
# OPERACIONES DE EVENTOS (MEJORADAS)
# ============================================================

async def get_events_with_categories(user_id: str, days: int = 30) -> list:
    """Obtiene eventos con categorías para gráficas"""
    cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)
    
    cursor = events_collection.find({
        "user_id": ObjectId(user_id),
        "start_datetime": {"$gte": cutoff}
    })
    
    events = []
    async for event in cursor:
        events.append(event_helper(event))
    return events

async def get_events_grouped_by_category(user_id: str, days: int = 30) -> dict:
    """Eventos agrupados por categoría (para gráfica de pastel)"""
    events = await get_events_with_categories(user_id, days)
    
    categories = {}
    for event in events:
        cat = event.get("category") or event.get("event_type", "Sin categoría")
        if cat not in categories:
            categories[cat] = {"count": 0, "events": []}
        categories[cat]["count"] += 1
        categories[cat]["events"].append(event["title"])
    
    return categories

async def get_events_grouped_by_hour(user_id: str, days: int = 30) -> dict:
    """Eventos agrupados por hora del día (para mapa de calor)"""
    events = await get_events_with_categories(user_id, days)
    
    hours = {h: 0 for h in range(24)}
    for event in events:
        if event.get("start_datetime"):
            hour = datetime.datetime.fromisoformat(event["start_datetime"]).hour
            hours[hour] += 1
    
    return hours

async def get_events_grouped_by_day(user_id: str, days: int = 30) -> dict:
    """Eventos agrupados por día de la semana"""
    events = await get_events_with_categories(user_id, days)
    
    days_map = {0: "Lun", 1: "Mar", 2: "Mié", 3: "Jue", 4: "Vie", 5: "Sáb", 6: "Dom"}
    day_counts = {d: 0 for d in days_map.values()}
    
    for event in events:
        if event.get("start_datetime"):
            day = datetime.datetime.fromisoformat(event["start_datetime"]).weekday()
            day_counts[days_map[day]] += 1
    
    return day_counts