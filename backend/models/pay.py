from pydantic import BaseModel, Field
from datetime import datetime


class PaymentTransaction(BaseModel):
    order_id: int
    tenant_id: int
    payment_account_id: int
    payment_channel: str = Field(..., regex="^(lipa_namba|selcom_namba)$")
    receipt_reference: str
    payer_phone: str
    payer_name: str | None = None
    amount_paid_tzs: float = Field(..., gt=0)
    receipt_screenshot_url: str | None = None
    status: str = Field(default="pending", regex="^(pending|confirmed|rejected)$")
    confirmed_by_admin_id: int | None = None
    confirmed_at: datetime | None = None
    admin_remarks: str | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class UpdatePaymentTransaction(BaseModel):
    status: str = Field(..., regex="^(pending|confirmed|rejected)$")
    confirmed_by_admin_id: int | None = None
    confirmed_at: datetime | None = None
    admin_remarks: str | None = None
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class GetPaymentTransaction(BaseModel):
    id: int
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class GetAllPaymentTransactions(BaseModel):
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class DeletePaymentTransaction(BaseModel):
    id: int
    updated_at: datetime = Field(default_factory=datetime.utcnow)






