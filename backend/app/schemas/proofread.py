from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class ProofreadTaskCreate(BaseModel):
    package_id: int
    round: str = "一校"
    created_by: Optional[str] = None


class ProofreadTaskRead(BaseModel):
    id: int
    package_id: int
    round: str
    status: str
    created_by: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None
    total_units: int
    completed_units: int

    model_config = {"from_attributes": True}


class ProofreadResultRead(BaseModel):
    id: int
    task_id: int
    unit_id: int
    ai_conclusion: Optional[str] = None
    ai_markdown_output: Optional[str] = None
    ai_status: str
    previous_ai_output: Optional[str] = None
    retry_count: int = 0
    human_action: str
    human_note: Optional[str] = None
    updated_at: datetime

    model_config = {"from_attributes": True}


class ProofreadResultUpdate(BaseModel):
    human_action: Optional[str] = None  # pending | reviewed
    human_note: Optional[str] = None
