from pydantic import BaseModel, EmailStr, Field
from app.models.plan import PlanType

class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)
    full_name: str = ""

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserOut(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    preferences: dict = {}

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"

class UserRegister(BaseModel):
    email: str
    password: str
    full_name: str = ""
    plan: PlanType = PlanType.ONE


