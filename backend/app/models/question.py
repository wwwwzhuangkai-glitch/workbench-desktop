import json
from sqlalchemy import String, Text, Integer, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class QuestionUnit(Base):
    __tablename__ = "question_units"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    package_id: Mapped[int] = mapped_column(Integer, ForeignKey("packages.id"), index=True)

    primary_question_id: Mapped[str] = mapped_column(String(20), index=True)
    unit_type: Mapped[str] = mapped_column(String(20), default="single")
    question_type: Mapped[str] = mapped_column(String(20), nullable=True)
    subject: Mapped[str] = mapped_column(String(50), nullable=True)
    module: Mapped[str] = mapped_column(String(100), nullable=True)

    stem_latex: Mapped[str] = mapped_column(Text, nullable=True)
    answer: Mapped[str] = mapped_column(Text, nullable=True)
    solution_latex: Mapped[str] = mapped_column(Text, nullable=True)

    # JSON stored as Text (SQLite has no native JSONB)
    _options: Mapped[str] = mapped_column("options", Text, nullable=True)
    _images: Mapped[str] = mapped_column("images", Text, nullable=True)
    _sub_questions: Mapped[str] = mapped_column("sub_questions", Text, nullable=True)

    order_index: Mapped[int] = mapped_column(Integer, default=0)

    package = relationship("Package", back_populates="questions")
    proofread_results = relationship("ProofreadResult", back_populates="question_unit", cascade="all, delete-orphan")

    @property
    def options(self):
        if not self._options:
            return None
        try:
            return json.loads(self._options)
        except (json.JSONDecodeError, TypeError):
            return None

    @options.setter
    def options(self, value):
        self._options = json.dumps(value, ensure_ascii=False) if value is not None else None

    @property
    def images(self):
        if not self._images:
            return []
        try:
            return json.loads(self._images)
        except (json.JSONDecodeError, TypeError):
            return []

    @images.setter
    def images(self, value):
        self._images = json.dumps(value, ensure_ascii=False) if value is not None else None

    @property
    def sub_questions(self):
        if not self._sub_questions:
            return []
        try:
            return json.loads(self._sub_questions)
        except (json.JSONDecodeError, TypeError):
            return []

    @sub_questions.setter
    def sub_questions(self, value):
        self._sub_questions = json.dumps(value, ensure_ascii=False) if value is not None else None
