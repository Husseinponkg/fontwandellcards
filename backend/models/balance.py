from pydantic import BaseModel, EmailStr, Field
from datetime import datetime



class tenantbalance(BaseModel):
    tenant_id:int
    sms_balance:float
    whatsapp_balance:float
    email_balance:float
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class updatetenantbalance(BaseModel):
    tenant_id:int
    sms_balance:float
    whatsapp_balance:float
    email_balance:float
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class deletetenantbalance(BaseModel):
    tenant_id:int
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class gettenantbalance(BaseModel):
    tenant_id:int
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class getalltenantbalances(BaseModel):
    updated_at:datetime = Field(default_factory=datetime.utcnow)