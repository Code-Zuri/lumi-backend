# app/routers/auth.py
from fastapi import APIRouter, HTTPException, status
from app.models.user import UserRegister, UserLogin, UserOut, Token
from app.core.security import get_password_hash, verify_password, create_access_token
from app.db.mongodb import get_user_by_email, create_user, user_helper, update_last_login

router = APIRouter()


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register(user: UserRegister):
    """Registra un nuevo usuario"""
    if await get_user_by_email(user.email):
        raise HTTPException(status_code=400, detail="El email ya está registrado")

    hashed = get_password_hash(user.password)

    new_user = await create_user(
        email=user.email,
        hashed_password=hashed,
        full_name=user.full_name,
        plan=user.plan.value if hasattr(user.plan, 'value') else user.plan,
        role=user.role.value if hasattr(user.role, 'value') else user.role,
        birth_date=user.birth_date,
        gender=user.gender,
        profile_picture=user.profile_picture,
        phone=user.phone,
        timezone=user.timezone,
    )

    return user_helper(new_user)


@router.post("/login", response_model=Token)
async def login(user: UserLogin):
    """Inicia sesión y devuelve token JWT"""
    db_user = await get_user_by_email(user.email)
    if not db_user or not verify_password(user.password, db_user["hashed_password"]):
        raise HTTPException(status_code=401, detail="Credenciales incorrectas")

    await update_last_login(str(db_user["_id"]))

    access_token = create_access_token(data={"sub": str(db_user["_id"]), "role": db_user.get("role", "user")})
    return {"access_token": access_token, "token_type": "bearer", "role": db_user.get("role", "user")}