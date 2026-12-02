from pydantic import BaseModel, EmailStr, Field
from datetime import datetime


class RegisterAdmin(BaseModel):
    name:str
    email:EmailStr
    password:str
    created_at:datetime = Field(default_factory=datetime.utcnow)
    updated_at:datetime = Field(default_factory=datetime.utcnow)
class LoginAdmin(BaseModel):
    email:EmailStr
    password:str