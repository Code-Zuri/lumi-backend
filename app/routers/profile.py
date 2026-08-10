# app/routers/profile.py
from fastapi import APIRouter, HTTPException, Depends
from app.core.dependencies import get_current_user
from app.models.user import UserOut, UserProfileUpdate
from app.db.mongodb import user_helper, update_user_profile

router = APIRouter()


@router.get("/me", response_model=UserOut)
async def get_my_profile(current_user: dict = Depends(get_current_user)):
    return user_helper(current_user)


@router.put("/me", response_model=UserOut)
async def update_my_profile(
    updates: UserProfileUpdate,
    current_user: dict = Depends(get_current_user)
):
    user_id = str(current_user["_id"])
    update_data = updates.dict(exclude_unset=True, exclude_none=True)
    if not update_data:
        raise HTTPException(status_code=400, detail="No hay datos para actualizar")
    updated_user = await update_user_profile(user_id, update_data)
    return user_helper(updated_user)


@router.put("/me/picture")
async def update_profile_picture(
    picture: dict,
    current_user: dict = Depends(get_current_user)
):
    user_id = str(current_user["_id"])
    base64_image = picture.get("profile_picture")
    if not base64_image:
        raise HTTPException(status_code=400, detail="Imagen requerida")
    await update_user_profile(user_id, {"profile_picture": base64_image})
    return {"message": "Foto de perfil actualizada"}


@router.delete("/me/picture")
async def delete_profile_picture(current_user: dict = Depends(get_current_user)):
    user_id = str(current_user["_id"])
    await update_user_profile(user_id, {"profile_picture": None})
    return {"message": "Foto de perfil eliminada"}