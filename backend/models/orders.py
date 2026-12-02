from pydantic import BaseModel, Field
from datetime import datetime



class createorder(BaseModel):
    tenant_id:int
    package_id:int
    sms_credits_ordered:int
    whatsapp_credits_ordered:int
    email_credits_ordered:int
    total_amount_tzs:float
    status:str = Field(default='awaiting_payment')
    created_at:datetime = Field(default_factory=datetime.utcnow)
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class updateorder(BaseModel):
    tenant_id:int
    package_id:int
    sms_credits_ordered:int
    whatsapp_credits_ordered:int
    email_credits_ordered:int
    total_amount_tzs:float
    status:str
    updated_at:datetime = Field(default_factory=datetime.utcnow)


class deleteorder(BaseModel):
    id:int
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class getorder(BaseModel):
    id:int
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class getallorders(BaseModel):
    updated_at:datetime = Field(default_factory=datetime.utcnow)
