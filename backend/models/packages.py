from pydantic import BaseModel, Field
from datetime import datetime


class PackageBase(BaseModel):
    name: str
    price_tzs: float
    sms_credits: int = 0
    whatsapp_credits: int = 0
    email_credits: int = 0
    description: str | None = None
    is_active: bool = True


class createpackage(PackageBase):
    created_by_admin_id: int | None = None


class updatepackage(PackageBase):
    pass


class deletepackage(BaseModel):
    id: int


class getpackage(BaseModel):
    id: int


class getallpackages(BaseModel):
    pass
