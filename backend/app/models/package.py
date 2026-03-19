from sqlalchemy import String, DateTime, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func
from app.database import Base


class Package(Base):
    __tablename__ = "packages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    source_id: Mapped[str] = mapped_column(String(20), unique=True, index=True)  # e.g. jy307377
    subject: Mapped[str] = mapped_column(String(50), nullable=True)
    total_units: Mapped[int] = mapped_column(Integer, default=0)
    imported_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    questions = relationship("QuestionUnit", back_populates="package", cascade="all, delete-orphan")
    proofread_tasks = relationship("ProofreadTask", back_populates="package", cascade="all, delete-orphan")
