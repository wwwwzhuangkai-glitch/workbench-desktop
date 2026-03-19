from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.database import get_db
from app.models.question import QuestionUnit
from app.schemas.question import QuestionUnitRead, QuestionUnitList
from typing import List, Optional

router = APIRouter(prefix="/api/questions", tags=["questions"])


@router.get("/", response_model=List[QuestionUnitList])
async def list_questions(
    package_id: Optional[int] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=1000),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(QuestionUnit).order_by(QuestionUnit.order_index)
    if package_id is not None:
        stmt = stmt.where(QuestionUnit.package_id == package_id)
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(stmt)
    units = result.scalars().all()

    # Build list items with stem preview
    items = []
    for u in units:
        item = QuestionUnitList(
            id=u.id,
            package_id=u.package_id,
            primary_question_id=u.primary_question_id,
            unit_type=u.unit_type,
            question_type=u.question_type,
            subject=u.subject,
            order_index=u.order_index,
            stem_preview=u.stem_latex[:80] if u.stem_latex else None,
        )
        items.append(item)
    return items


@router.get("/{unit_id}", response_model=QuestionUnitRead)
async def get_question(unit_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(QuestionUnit).where(QuestionUnit.id == unit_id))
    unit = result.scalar_one_or_none()
    if not unit:
        raise HTTPException(status_code=404, detail="Question unit not found")
    return unit
