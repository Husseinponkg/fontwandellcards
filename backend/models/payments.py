from pydantic import BaseModel, EmailStr, Field
from datetime import datetime



class platfrompayment(BaseModel):
    payment_type:str
    network_or_provider:str
    till_number:str
    account_number:str
    ussd_instructions:str
    is_active:bool
    created_at:datetime = Field(default_factory=datetime.utcnow)
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class updateplatformpayment(BaseModel):
    payment_type:str
    network_or_provider:str
    till_number:str
    account_number:str
    ussd_instructions:str
    is_active:bool
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class deleteplatformpayment(BaseModel):
    id:int
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class getplatformpayment(BaseModel):
    id:int
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class getallplatformpayments(BaseModel):
    updated_at:datetime = Field(default_factory=datetime.utcnow)