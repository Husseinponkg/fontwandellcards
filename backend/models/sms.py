
from pydantic import BaseModel, Field,  EmailStr
from datetime import datetime



class sendmessage(BaseModel):
    tenant_id:int
    activity_id:int
    invitation_id:int
    campaign_id:int | None = None
    dispatch_mode:str = 'single'
    channel:str
    recipient:str
    message_content:str
    media_image_url:str | None = None
    interactive_link:str | None = None
    credits_used:int = 1
    provider_message_id:str | None = None
    status:str = 'queued'
    error_reason:str | None = None
    sent_at:datetime | None = None
    delivered_at:datetime | None = None
    created_at:datetime = Field(default_factory=datetime.utcnow)
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class updatemessage(BaseModel):
    tenant_id:int
    activity_id:int
    invitation_id:int
    campaign_id:int | None = None
    dispatch_mode:str
    channel:str
    recipient:str
    message_content:str
    media_image_url:str | None = None
    interactive_link:str | None = None
    credits_used:int
    provider_message_id:str | None = None
    status:str
    error_reason:str | None = None
    sent_at:datetime | None = None
    delivered_at:datetime | None = None
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class deletemessage(BaseModel):
    id:int
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class getmessage(BaseModel):
    id:int
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class getallmessages(BaseModel):
    updated_at:datetime = Field(default_factory=datetime.utcnow)


class createcampaign(BaseModel):
    tenant_id:int
    activity_id:int
    target_card_type:str
    campaign_name:str
    channel:str
    message_subject:str | None = None
    message_body:str
    total_recipients:int = 0
    total_credits_used:int = 0
    status:str = 'queued'
    scheduled_at:datetime | None = None
    created_at:datetime = Field(default_factory=datetime.utcnow)
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class updatecampaign(BaseModel):
    tenant_id:int
    activity_id:int
    target_card_type:str
    campaign_name:str
    channel:str
    message_subject:str | None = None
    message_body:str
    total_recipients:int
    total_credits_used:int
    status:str
    scheduled_at:datetime | None = None
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class deletecampaign(BaseModel):
    id:int
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class getcampaign(BaseModel):
    id:int
    updated_at:datetime = Field(default_factory=datetime.utcnow)

class getallcampaigns(BaseModel):
    updated_at:datetime = Field(default_factory=datetime.utcnow)



class BalanceResponse(BaseModel):
    sms_balance: float | int = 0
    over_draft: float | int | None = None
    type: str | None = None
    default_balance: float | int | None = None
    default: str | None = None
    display: str | None = None
    currency: str | None = None
    source: str | None = None

    model_config = {"extra": "allow"}
