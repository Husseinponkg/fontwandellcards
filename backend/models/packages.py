from pydantic import BaseModel, EmailStr, Field
from datetime import datetime



class createpackage(BaseModel):
    name:str
    price_tzs:float
    sms_credits:int
    whatsapp_credits:int
    email_credits:int
    description:str
    is_active:bool
    created_at:datetime = Field(default_factory=datetime.utcnow)
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class updatepackage(BaseModel):
    name:str
    price_tzs:float
    sms_credits:int
    whatsapp_credits:int
    email_credits:int
    description:str
    is_active:bool
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class deletepackage(BaseModel):
    id:int
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class getpackage(BaseModel):
    id:int
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class getallpackages(BaseModel):
    updated_at:datetime = Field(default_factory=datetime.utcnow)
