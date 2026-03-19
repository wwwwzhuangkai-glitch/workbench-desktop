from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class PackageCreate(BaseModel):
    source_id: str
    subject: Optional[str] = None


class PackageRead(BaseModel):
    id: int
    source_id: str
    subject: Optional[str] = None
    total_units: int
    imported_at: datetime

    model_config = {"from_attributes": True}
