# app/models/user.py
from pydantic import BaseModel, EmailStr, Field
from typing import Optional

class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)
    full_name: str = ""
    plan: str = "lumine_one"
    birth_date: Optional[str] = None      # "YYYY-MM-DD"
    gender: Optional[str] = None           # "male", "female", "other"
    profile_picture: Optional[str] = None  # Base64
    phone: Optional[str] = None
    timezone: str = "UTC"

class UserProfileUpdate(BaseModel):
    full_name: Optional[str] = None
    birth_date: Optional[str] = None
    gender: Optional[str] = None
    profile_picture: Optional[str] = None
    phone: Optional[str] = None
    timezone: Optional[str] = None

class UserOut(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    birth_date: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[str] = None
    profile_picture: Optional[str] = None
    phone: Optional[str] = None
    timezone: str
    plan: str
    preferences: dict = {}
    usage: dict = {}
    created_at: Optional[str] = None
    last_login: Optional[str] = None

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"