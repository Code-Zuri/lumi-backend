from fastapi import Depends, HTTPException, status
from app.core.dependencies import get_current_user

async def get_admin_user(current_user: dict = Depends(get_current_user)):
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Acceso solo para administradores")
    return current_user