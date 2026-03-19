from sqlalchemy import String, Text, Integer, ForeignKey, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func
from app.database import Base


class ProofreadTask(Base):
    """一次校对任务（一校/二校/三校），对应一个题包"""
    __tablename__ = "proofread_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    package_id: Mapped[int] = mapped_column(Integer, ForeignKey("packages.id"), index=True)

    # 校次: "一校" | "二校" | "三校"
    round: Mapped[str] = mapped_column(String(10), default="一校")

    # Task status: "pending" | "running" | "completed" | "failed"
    status: Mapped[str] = mapped_column(String(20), default="pending")

    created_by: Mapped[str] = mapped_column(String(100), nullable=True)
    created_at = mapped_column(DateTime, server_default=func.now())
    completed_at = mapped_column(DateTime, nullable=True)

    # Summary stats
    total_units: Mapped[int] = mapped_column(Integer, default=0)
    completed_units: Mapped[int] = mapped_column(Integer, default=0)

    package = relationship("Package", back_populates="proofread_tasks")
    results = relationship("ProofreadResult", back_populates="task", cascade="all, delete-orphan")


class ProofreadResult(Base):
    """单道题的AI校对结果及人工处理状态"""
    __tablename__ = "proofread_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    task_id: Mapped[int] = mapped_column(Integer, ForeignKey("proofread_tasks.id"), index=True)
    unit_id: Mapped[int] = mapped_column(Integer, ForeignKey("question_units.id"), index=True)

    # AI output
    ai_conclusion: Mapped[str] = mapped_column(String(20), nullable=True)
    ai_markdown_output: Mapped[str] = mapped_column(Text, nullable=True)

    # AI processing status: "pending" | "processing" | "done" | "error"
    ai_status: Mapped[str] = mapped_column(String(20), default="pending")

    # Multi-turn retry support
    previous_ai_output: Mapped[str] = mapped_column(Text, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0)

    # Human action: "pending" | "reviewed"
    human_action: Mapped[str] = mapped_column(String(20), default="pending")
    human_note: Mapped[str] = mapped_column(Text, nullable=True)

    updated_at = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    task = relationship("ProofreadTask", back_populates="results")
    question_unit = relationship("QuestionUnit", back_populates="proofread_results")
