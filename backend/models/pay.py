from pydantic import BaseModel, Field
from datetime import datetime


class PaymentTransaction(BaseModel):
    order_id: int
    tenant_id: int
    payment_account_id: int
    payment_channel: str = Field(pattern="^(lipa_namba|selcom_namba)$")
    receipt_reference: str
    payer_phone: str
    payer_name: str | None = None
    amount_paid_tzs: float = Field(gt=0)
    receipt_screenshot_url: str | None = None
    status: str = Field(default="pending", pattern="^(pending|confirmed|rejected)$")
    confirmed_by_admin_id: int | None = None
    confirmed_at: datetime | None = None
    admin_remarks: str | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class UpdatePaymentTransaction(BaseModel):
    status: str = Field(pattern="^(pending|confirmed|rejected)$")
    confirmed_by_admin_id: int | None = None
    confirmed_at: datetime | None = None
    admin_remarks: str | None = None
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class GetPaymentTransaction(BaseModel):
    id: int


class GetAllPaymentTransactions(BaseModel):
    pass


class DeletePaymentTransaction(BaseModel):
    id: int
