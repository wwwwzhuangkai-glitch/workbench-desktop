from sqlalchemy import String, Integer, DateTime
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func
from app.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    username: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    # role: "admin" | "editor" | "reviewer"
    role: Mapped[str] = mapped_column(String(20), default="editor")
    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now())
