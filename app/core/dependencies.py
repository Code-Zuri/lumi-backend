from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from app.core.security import decode_access_token
from app.db.mongodb import get_user_by_id
from app.models.plan import PLANS, PlanType
from app.services.usage_service import check_limit, increment_usage

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

async def get_current_user(token: str = Depends(oauth2_scheme)):
    user_id = decode_access_token(token)
    if user_id is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token inválido")
    user = await get_user_by_id(user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuario no encontrado")
    return user

async def check_plan_limit(limit_type: str):
    """Middleware que verifica si el usuario no excedió su límite"""
    async def verifier(current_user: dict = Depends(get_current_user)):
        can_use = await check_limit(str(current_user["_id"]), limit_type)
        if not can_use:
            raise HTTPException(
                status_code=429,
                detail=f"Has alcanzado el límite de tu plan. Actualiza a Lumine Nexus o Quantum para continuar."
            )
        return current_user
    return verifier


