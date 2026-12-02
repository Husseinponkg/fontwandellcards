from pydantic import BaseModel, Field
from datetime import datetime


class ReportExport(BaseModel):
    tenant_id: int
    activity_id: int
    report_type: str
    file_format: str = 'xlsx'
    file_url: str
    generated_by_email: str | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


class UpdateReportExport(BaseModel):
    report_type: str
    file_format: str = 'xlsx'
    file_url: str
    generated_by_email: str | None = None
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class GetReportExport(BaseModel):
    id: int
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class GetAllReportExports(BaseModel):
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class DeleteReportExport(BaseModel):
    id: int
    updated_at: datetime = Field(default_factory=datetime.utcnow)

  