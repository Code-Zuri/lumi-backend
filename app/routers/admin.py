from fastapi import APIRouter, Depends, HTTPException
from datetime import datetime, timezone
from app.core.admin_dependencies import get_admin_user
from app.services.admin_analytics_service import get_admin_dashboard_data, get_user_analytics

router = APIRouter()


@router.get("/admin/dashboard")
async def admin_dashboard(current_user: dict = Depends(get_admin_user)):
    """Dashboard principal del administrador con todas las métricas"""
    data = await get_admin_dashboard_data()
    return data


@router.get("/admin/users")
async def admin_users(user_id: str = None, current_user: dict = Depends(get_admin_user)):
    """Lista de usuarios o detalle de uno específico"""
    data = await get_user_analytics(user_id)
    return data


@router.get("/admin/stats")
async def admin_quick_stats(current_user: dict = Depends(get_admin_user)):
    """Estadísticas rápidas para el header del dashboard"""
    from app.db.mongodb import users_collection, events_collection
    total_users = await users_collection.count_documents({})
    total_events = await events_collection.count_documents({})
    from datetime import datetime, timedelta, timezone
    cutoff = datetime.now(timezone.utc) - timedelta(days=7)
    active = await users_collection.count_documents({"last_login": {"$gte": cutoff}})
    return {"total_users": total_users, "total_events": total_events, "active_users_7d": active}

@router.put("/admin/users/{user_id}/role")
async def change_user_role(
    user_id: str,
    role: dict,
    current_user: dict = Depends(get_admin_user)
):
    """Cambia el rol de un usuario (solo admin)"""
    from app.db.mongodb import users_collection
    from bson import ObjectId
    
    new_role = role.get("role")
    if new_role not in ["admin", "user"]:
        raise HTTPException(status_code=400, detail="Rol inválido. Debe ser 'admin' o 'user'")
    
    result = await users_collection.update_one(
        {"_id": ObjectId(user_id)},
        {"$set": {"role": new_role}}
    )
    
    if result.modified_count == 0:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    
    return {"message": f"Rol actualizado a {new_role}"}

@router.post("/admin/setup")
async def setup_first_admin(user: dict):
    """
    Crea el primer administrador del sistema.
    Solo funciona si no hay ningún admin todavía.
    """
    from app.db.mongodb import users_collection, get_user_by_email
    from app.core.security import get_password_hash
    
    # Verificar si ya existe un admin
    existing_admin = await users_collection.find_one({"role": "admin"})
    if existing_admin:
        raise HTTPException(status_code=400, detail="Ya existe un administrador. Usa el panel de admin para crear más.")
    
    # Verificar si el email ya existe
    email = user.get("email")
    if not email:
        raise HTTPException(status_code=400, detail="Email requerido")
    
    existing_user = await get_user_by_email(email)
    if existing_user:
        # Actualizar este usuario a admin
        await users_collection.update_one(
            {"email": email},
            {"$set": {"role": "admin"}}
        )
        return {"message": f"Usuario {email} actualizado a administrador"}
    
    # Crear nuevo admin
    password = user.get("password", "admin123")
    full_name = user.get("full_name", "Administrador")
    
    hashed = get_password_hash(password)
    new_user = {
        "email": email,
        "hashed_password": hashed,
        "full_name": full_name,
        "role": "admin",
        "plan": "lumine_quantum",
        "plan_updated_at": datetime.now(timezone.utc),
        "usage": {"whisper_minutes_this_month": 0, "elevenlabs_minutes_this_month": 0, "total_events": 0, "total_conversations": 0},
        "preferences": {"language": "es", "notifications_enabled": True, "dark_mode": True},
        "created_at": datetime.now(timezone.utc),
        "last_login": datetime.now(timezone.utc),
    }
    
    result = await users_collection.insert_one(new_user)
    return {"message": "Administrador creado exitosamente", "user_id": str(result.inserted_id), "email": email}

@router.get("/admin/setup")
async def check_admin():
    """Verifica quién es el admin actual"""
    from app.db.mongodb import users_collection
    
    admin = await users_collection.find_one({"role": "admin"})
    if admin:
        return {
            "exists": True,
            "email": admin.get("email"),
            "name": admin.get("full_name"),
        }
    return {"exists": False, "message": "No hay admin"}