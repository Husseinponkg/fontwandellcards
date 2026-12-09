from pydantic import BaseModel, Field
from datetime import datetime


class PlatformPaymentAccount(BaseModel):
    payment_type: str
    network_or_provider: str
    till_number: str
    account_name: str
    ussd_instructions: str | None = None
    is_active: bool = True


class UpdatePlatformPaymentAccount(PlatformPaymentAccount):
    pass


class CreateOrderRequest(BaseModel):
    package_id: int


class PaymentTransactionCreate(BaseModel):
    order_id: int
    payment_account_id: int
    payment_channel: str = Field(pattern="^(lipa_namba|selcom_namba)$")
    receipt_reference: str
    payer_phone: str
    payer_name: str | None = None
    amount_paid_tzs: float = Field(gt=0)
    receipt_screenshot_url: str | None = None


class PaymentTransactionReview(BaseModel):
    status: str = Field(pattern="^(confirmed|rejected)$")
    admin_remarks: str | None = None