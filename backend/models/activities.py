from pydantic import BaseModel, Field,EmailStr
from datetime import datetime



class Activity(BaseModel):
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

class UpdateActivity(BaseModel):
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

class DeleteActivity(BaseModel):
    id:int
    updated_at:datetime = Field(default_factory=datetime.utcnow)


class GetActivity(BaseModel):
    id:int
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class GetAllActivities(BaseModel):
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class ActivityInvitation(BaseModel):
    tenant_id:int
    activity_id:int
    card_template_id:int | None = None
    card_type:str = 'invitation'
    invitee_name:str
    invitee_phone:str | None = None
    invitee_email:EmailStr | None = None
    number_of_invites:int = 1
    status:str = 'pending'
    created_at:datetime = Field(default_factory=datetime.utcnow)
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class UpdateActivityInvitation(BaseModel):
    tenant_id:int
    activity_id:int
    card_template_id:int | None = None
    card_type:str
    invitee_name:str
    invitee_phone:str | None = None
    invitee_email:EmailStr | None = None
    number_of_invites:int
    status:str
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class DeleteActivityInvitation(BaseModel):
    id:int
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class GetActivityInvitation(BaseModel):
    id:int
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class GetAllActivityInvitations(BaseModel):
    updated_at:datetime = Field(default_factory=datetime.utcnow)


class Contribution(BaseModel):
    tenant_id:int
    activity_id:int
    invitation_id:int
    pledged_amount:float = 0.00
    paid_amount:float = 0.00
    payment_method:str | None = None
    payment_reference:str | None = None
    payment_note:str | None = None
    created_at:datetime = Field(default_factory=datetime.utcnow)
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class UpdateContribution(BaseModel):
    tenant_id:int
    activity_id:int
    invitation_id:int
    pledged_amount:float
    paid_amount:float
    payment_method:str | None = None
    payment_reference:str | None = None
    payment_note:str | None = None
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class DeleteContribution(BaseModel):
    id:int
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class GetContribution(BaseModel):
    id:int
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class GetAllContributions(BaseModel):
    updated_at:datetime = Field(default_factory=datetime.utcnow)



