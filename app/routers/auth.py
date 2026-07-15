from fastapi import APIRouter, HTTPException, status
from app.models.user import UserRegister, UserLogin, UserOut, Token
from app.core.security import get_password_hash, verify_password, create_access_token
from app.db.mongodb import get_user_by_email, create_user, user_helper

router = APIRouter()

@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register(user: UserRegister):
    if await get_user_by_email(user.email):
        raise HTTPException(status_code=400, detail="El email ya está registrado")
    hashed = get_password_hash(user.password)
    new_user = await create_user(user.email, hashed, user.full_name, user.plan.value)
    return user_helper(new_user)

@router.post("/login", response_model=Token)
async def login(user: UserLogin):
    db_user = await get_user_by_email(user.email)
    if not db_user or not verify_password(user.password, db_user["hashed_password"]):
        raise HTTPException(status_code=401, detail="Credenciales incorrectas")
    access_token = create_access_token(data={"sub": str(db_user["_id"])})
    return {"access_token": access_token, "token_type": "bearer"}


