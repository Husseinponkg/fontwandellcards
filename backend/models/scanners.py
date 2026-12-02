from pydantic import BaseModel, Field
from datetime import datetime


class Scanner(BaseModel):
    tenant_id: int
    activity_id: int
    scanner_name: str
    phone: str | None = None
    access_pin: str  # hash only
    gate_label: str = 'Main Entrance'
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class ScanLog(BaseModel):
    tenant_id: int
    activity_id: int
    invitation_id: int | None = None
    scanner_id: int | None = None
    scanned_qr_code: str
    guests_admitted: int = 0
    scan_result: str  # valid, partial_admitted, already_fully_used, not_accepted, invalid_qr, wrong_activity, exceeds_pax
    notes: str | None = None
    scanned_at: datetime = Field(default_factory=datetime.utcnow)

class UpdateScanner(BaseModel):
    scanner_name: str | None = None
    phone: str | None = None
    access_pin: str | None = None  # hash only
    gate_label: str | None = None
    is_active: bool | None = None
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class DeleteScanner(BaseModel):
    id: int
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class GetScanner(BaseModel):
    id: int
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class GetAllScanners(BaseModel):
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class GetScanLog(BaseModel):
    id: int
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class GetAllScanLogs(BaseModel):
    updated_at: datetime = Field(default_factory=datetime.utcnow)

