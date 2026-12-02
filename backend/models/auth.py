from pydantic import BaseModel, EmailStr, Field
from datetime import datetime

class RegisterTenant(BaseModel):
    name:str
    email:EmailStr
    password:str
    phone:str
    created_at:datetime = Field(default_factory=datetime.utcnow)
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class LoginTenant(BaseModel):
    email:EmailStr
    password:str
class UpdateTenant(BaseModel):
    name:str
    email:EmailStr
    phone:str
    updated_at:datetime = Field(default_factory=datetime.utcnow)
class GetTenant(BaseModel):
    id: int
    name: str
    email: EmailStr
    phone: str
    created_at: datetime
    updated_at: datetime

class GetAllTenants(BaseModel):
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class DeleteTenant(BaseModel):
    id: int
    updated_at:datetime = Field(default_factory=datetime.utcnow)