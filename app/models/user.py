from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from enum import Enum

class PlanType(str, Enum):
    ONE = "lumine_one"
    NEXUS = "lumine_nexus"
    QUANTUM = "lumine_quantum"

class UserRole(str, Enum):
    ADMIN = "admin"
    USER = "user"

class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)
    full_name: str = ""
    plan: PlanType = PlanType.ONE
    role: UserRole = UserRole.USER  # ← NUEVO
    birth_date: Optional[str] = None
    gender: Optional[str] = None
    profile_picture: Optional[str] = None
    phone: Optional[str] = None
    timezone: str = "UTC"

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserOut(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    role: str = "user"  # ← NUEVO
    birth_date: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[str] = None
    profile_picture: Optional[str] = None
    phone: Optional[str] = None
    timezone: str = "UTC"
    plan: str = "lumine_one"
    preferences: dict = {}
    usage: dict = {}
    created_at: Optional[str] = None
    last_login: Optional[str] = None

class UserProfileUpdate(BaseModel):
    full_name: Optional[str] = None
    birth_date: Optional[str] = None
    gender: Optional[str] = None
    profile_picture: Optional[str] = None
    phone: Optional[str] = None
    timezone: Optional[str] = None

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str = "user"  # ← NUEVO