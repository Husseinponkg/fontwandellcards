from pydantic import BaseModel, EmailStr, Field
from datetime import datetime


class CreateCardTemplate(BaseModel):
    tenant_id: int
    activity_id: int
    card_type: str
    name: str
    header: str
    footer: str
    html_template: str
    preview_image_url: str
    design_config: dict = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class UpdateCardTemplate(BaseModel):
    tenant_id: int
    activity_id: int
    card_type: str
    name: str
    header: str
    footer: str
    html_template: str
    preview_image_url: str
    design_config: dict = Field(default_factory=dict)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class DeleteCardTemplate(BaseModel):
    id: int
    tenant_id: int
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class GetCardTemplate(BaseModel):
    id: int
    tenant_id: int
    activity_id: int
    card_type: str
    name: str
    header: str
    footer: str
    html_template: str
    preview_image_url: str
    design_config: dict = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class GetAllCardTemplates(BaseModel):
    tenant_id: int
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class CardRenderQueue(BaseModel):
    tenant_id: int
    activity_id: int
    invitation_id: int
    status: str = Field(default='pending', regex='^(pending|processing|completed|failed)$')
    error_message: str = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class UpdateCardRenderQueue(BaseModel):
    id: int
    status: str = Field(..., regex='^(pending|processing|completed|failed)$')
    error_message: str = None
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class GetCardRenderQueue(BaseModel):
    id: int
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class GetAllCardRenderQueue(BaseModel):
    tenant_id: int
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class DeleteCardRenderQueue(BaseModel):
    id: int
    updated_at: datetime = Field(default_factory=datetime.utcnow)
