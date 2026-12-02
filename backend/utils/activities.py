from pydantic import BaseModel, Field
from datetime import datetime



class createactivity(BaseModel):
    tenant_id:int
    title:str
    activity_type:str = 'wedding'
    activity_date:datetime
    location_name:str
    location_map_url:str | None = None
    payment_instructions:str | None = None
    description:str | None = None
    status:str = 'upcoming'
    created_at:datetime = Field(default_factory=datetime.utcnow)
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class updateactivity(BaseModel):
    tenant_id:int
    title:str
    activity_type:str
    activity_date:datetime
    location_name:str
    location_map_url:str | None = None
    payment_instructions:str | None = None
    description:str | None = None
    status:str
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class deleteactivity(BaseModel):
    id:int
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class getactivity(BaseModel):
    id:int
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class getallactivities(BaseModel):
    updated_at:datetime = Field(default_factory=datetime.utcnow)

