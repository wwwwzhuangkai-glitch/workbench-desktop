from pydantic import BaseModel
from typing import Optional, List, Any


class QuestionUnitRead(BaseModel):
    id: int
    package_id: int
    primary_question_id: str
    unit_type: str
    question_type: Optional[str] = None
    subject: Optional[str] = None
    module: Optional[str] = None
    stem_latex: Optional[str] = None
    answer: Optional[str] = None
    solution_latex: Optional[str] = None
    options: Optional[dict] = None
    images: Optional[List[Any]] = None
    sub_questions: Optional[List[Any]] = None
    order_index: int

    model_config = {"from_attributes": True}


class QuestionUnitList(BaseModel):
    id: int
    package_id: int
    primary_question_id: str
    unit_type: str
    question_type: Optional[str] = None
    subject: Optional[str] = None
    order_index: int
    # Brief preview of stem (first 100 chars)
    stem_preview: Optional[str] = None

    model_config = {"from_attributes": True}
