import asyncio
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional

from app.database import get_db, AsyncSessionLocal
from app.models.proofread import ProofreadTask, ProofreadResult
from app.models.question import QuestionUnit
from app.schemas.proofread import (
    ProofreadTaskCreate, ProofreadTaskRead,
    ProofreadResultRead, ProofreadResultUpdate,
)
from app.services.ai import get_ai_adapter
from app.config import settings

router = APIRouter(prefix="/api/proofread", tags=["proofread"])


# ─── Tasks ─────────────────────────────────────────────────────────────────

@router.get("/tasks", response_model=List[ProofreadTaskRead])
async def list_tasks(
    package_id: Optional[int] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(ProofreadTask)
    if package_id is not None:
        stmt = stmt.where(ProofreadTask.package_id == package_id)
    stmt = stmt.order_by(ProofreadTask.created_at.desc())
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("/tasks", response_model=ProofreadTaskRead, status_code=201)
async def create_task(
    payload: ProofreadTaskCreate,
    db: AsyncSession = Depends(get_db),
):
    units_q = await db.execute(
        select(QuestionUnit).where(QuestionUnit.package_id == payload.package_id)
    )
    units = units_q.scalars().all()
    if not units:
        raise HTTPException(status_code=400, detail="No question units in this package")

    task = ProofreadTask(
        package_id=payload.package_id,
        round=payload.round,
        created_by=payload.created_by,
        total_units=len(units),
    )
    db.add(task)
    await db.flush()

    for unit in units:
        result_row = ProofreadResult(task_id=task.id, unit_id=unit.id)
        db.add(result_row)

    await db.commit()
    await db.refresh(task)
    return task


@router.post("/tasks/{task_id}/run", status_code=202)
async def run_task(
    task_id: int,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(ProofreadTask).where(ProofreadTask.id == task_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.status == "running":
        raise HTTPException(status_code=409, detail="Task already running")

    task.status = "running"
    await db.commit()

    background_tasks.add_task(_run_proofread_task, task_id)
    return {"message": f"Task {task_id} started", "task_id": task_id}


@router.get("/tasks/{task_id}", response_model=ProofreadTaskRead)
async def get_task(task_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(ProofreadTask).where(ProofreadTask.id == task_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


# ─── Batch retry failed ─────────────────────────────────────────────────────

@router.post("/tasks/{task_id}/retry-failed", status_code=202)
async def retry_failed_results(
    task_id: int,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Re-run AI proofreading for all failed/error results in a task."""
    result = await db.execute(select(ProofreadTask).where(ProofreadTask.id == task_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    # Find all error results
    failed_q = await db.execute(
        select(ProofreadResult).where(
            ProofreadResult.task_id == task_id,
            ProofreadResult.ai_status == "error",
        )
    )
    failed_rows = failed_q.scalars().all()
    if not failed_rows:
        return {"message": "No failed results to retry", "count": 0}

    # Reset status
    for row in failed_rows:
        row.ai_status = "pending"
    task.status = "running"
    await db.commit()

    background_tasks.add_task(_run_batch_retry, task_id, [r.id for r in failed_rows])
    return {"message": f"Retrying {len(failed_rows)} failed results", "count": len(failed_rows)}


# ─── Results ─────────────────────────────────────────────────────────────────

@router.get("/results", response_model=List[ProofreadResultRead])
async def list_results(
    task_id: int = Query(...),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(ProofreadResult).where(ProofreadResult.task_id == task_id)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.patch("/results/{result_id}", response_model=ProofreadResultRead)
async def update_result(
    result_id: int,
    payload: ProofreadResultUpdate,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(ProofreadResult).where(ProofreadResult.id == result_id))
    row = result.scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Result not found")

    if payload.human_action is not None:
        row.human_action = payload.human_action
    if payload.human_note is not None:
        row.human_note = payload.human_note

    await db.commit()
    await db.refresh(row)
    return row


@router.post("/results/{result_id}/retry", status_code=202)
async def retry_result(
    result_id: int,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Re-run AI proofreading for a single question unit (multi-turn with previous context)."""
    result = await db.execute(select(ProofreadResult).where(ProofreadResult.id == result_id))
    row = result.scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Result not found")

    # Save current AI output as previous (for multi-turn conversation)
    if row.ai_markdown_output and row.ai_status == "done":
        row.previous_ai_output = row.ai_markdown_output

    row.ai_status = "pending"
    row.retry_count = (row.retry_count or 0) + 1
    await db.commit()

    background_tasks.add_task(_run_single_result, result_id, use_multiturn=True)
    return {"message": "Retry started", "result_id": result_id}


# ─── Background task workers ───────────────────────────────────────────────

async def _run_proofread_task(task_id: int):
    """Run AI proofreading for all pending results in a task."""
    async with AsyncSessionLocal() as db:
        task_result = await db.execute(select(ProofreadTask).where(ProofreadTask.id == task_id))
        task = task_result.scalar_one_or_none()
        if not task:
            return

        results_q = await db.execute(
            select(ProofreadResult).where(ProofreadResult.task_id == task_id)
        )
        result_rows = results_q.scalars().all()

        max_concurrent = settings.MAX_CONCURRENT
        semaphore = asyncio.Semaphore(max_concurrent)
        coros = [_process_result_row(row.id, task.round, semaphore) for row in result_rows]
        await asyncio.gather(*coros, return_exceptions=True)

        await _finalize_task(task_id)


async def _run_batch_retry(task_id: int, result_ids: List[int]):
    """Re-run a batch of failed results."""
    async with AsyncSessionLocal() as db:
        task_result = await db.execute(select(ProofreadTask).where(ProofreadTask.id == task_id))
        task = task_result.scalar_one_or_none()
        if not task:
            return
        round_name = task.round

    max_concurrent = settings.MAX_CONCURRENT
    semaphore = asyncio.Semaphore(max_concurrent)
    coros = [_process_result_row(rid, round_name, semaphore) for rid in result_ids]
    await asyncio.gather(*coros, return_exceptions=True)

    await _finalize_task(task_id)


async def _finalize_task(task_id: int):
    """Update task status after processing completes."""
    async with AsyncSessionLocal() as db:
        task = await db.get(ProofreadTask, task_id)
        if task:
            task.status = "completed"
            task.completed_at = datetime.now(timezone.utc)
            done_q = await db.execute(
                select(ProofreadResult).where(
                    ProofreadResult.task_id == task_id,
                    ProofreadResult.ai_status == "done",
                )
            )
            task.completed_units = len(done_q.scalars().all())
            await db.commit()


async def _process_result_row(
    result_id: int,
    round_name: str,
    semaphore: asyncio.Semaphore,
    use_multiturn: bool = False,
):
    async with semaphore:
        async with AsyncSessionLocal() as db:
            row = await db.get(ProofreadResult, result_id)
            if not row or row.ai_status == "done":
                return

            unit = await db.get(QuestionUnit, row.unit_id)
            if not unit:
                return

            row.ai_status = "processing"
            await db.commit()

            previous_output = row.previous_ai_output if use_multiturn else None

        # Build COMPLETE question text (stem + options + answer + solution)
        question_text = _build_question_text(unit)
        # Collect image paths from the unit
        image_paths = _collect_image_paths(unit)

        try:
            adapter = get_ai_adapter()
            ai_result = await adapter.proofread(
                question_text=question_text,
                round=round_name,
                image_paths=image_paths,
                previous_ai_output=previous_output,
            )
            async with AsyncSessionLocal() as db:
                row = await db.get(ProofreadResult, result_id)
                if row:
                    row.ai_conclusion = ai_result.conclusion
                    row.ai_markdown_output = ai_result.markdown_output
                    row.ai_status = "done"
                    await db.commit()
        except Exception as e:
            async with AsyncSessionLocal() as db:
                row = await db.get(ProofreadResult, result_id)
                if row:
                    row.ai_status = "error"
                    row.ai_markdown_output = f"Error: {str(e)}"
                    await db.commit()


async def _run_single_result(result_id: int, use_multiturn: bool = False):
    async with AsyncSessionLocal() as db:
        row = await db.get(ProofreadResult, result_id)
        if not row:
            return
        task = await db.get(ProofreadTask, row.task_id)
        round_name = task.round if task else "一校"

    semaphore = asyncio.Semaphore(1)
    await _process_result_row(result_id, round_name, semaphore, use_multiturn=use_multiturn)


def _build_question_text(unit) -> str:
    """Build COMPLETE question text for AI — nothing should be missing.

    For single questions: stem + options + answer + solution
    For compound questions: main stem + each sub-question's full data
    """
    if unit.unit_type == "compound" and unit.sub_questions:
        return _build_compound_text(unit)
    return _build_single_text(unit)


def _build_single_text(unit) -> str:
    """Build complete text for a single question unit."""
    parts = []

    # Stem
    stem = unit.stem_latex or ""
    if stem:
        parts.append(f"【题干】\n{stem}")

    # Options (选项) — CRITICAL: previously missing for single questions!
    opts = unit.options
    if opts and isinstance(opts, dict):
        opts_lines = []
        for k in sorted(opts.keys()):
            opts_lines.append(f"{k}. {opts[k]}")
        parts.append("【选项】\n" + "\n".join(opts_lines))

    # Answer
    answer = unit.answer or ""
    if answer:
        parts.append(f"【答案】\n{answer}")

    # Solution
    solution = unit.solution_latex or ""
    if solution:
        parts.append(f"【解析】\n{solution}")

    return "\n\n".join(parts)


def _build_compound_text(unit) -> str:
    """Build complete text for a compound question unit."""
    parts = []

    # Main stem (shared material/passage)
    if unit.stem_latex:
        parts.append(f"【主干题干】\n{unit.stem_latex}")

    # Each sub-question with full data
    sub_questions = unit.sub_questions
    for i, sq in enumerate(sub_questions):
        sq_parts = [f"---\n第({i+1})小题 [ID: {sq.get('thisid', '?')}]："]

        if sq.get("stem_latex"):
            sq_parts.append(f"【题干】\n{sq['stem_latex']}")

        # Options
        opts = sq.get("options")
        if opts and isinstance(opts, dict):
            opts_lines = []
            for k in sorted(opts.keys()):
                opts_lines.append(f"{k}. {opts[k]}")
            sq_parts.append("【选项】\n" + "\n".join(opts_lines))

        if sq.get("answer"):
            sq_parts.append(f"【答案】\n{sq['answer']}")
        if sq.get("solution_latex"):
            sq_parts.append(f"【解析】\n{sq['solution_latex']}")

        parts.append("\n".join(sq_parts))

    return "\n\n".join(parts)


def _collect_image_paths(unit) -> list:
    """Collect all image paths/URLs from a question unit for AI upload."""
    import re
    paths = []
    seen = set()

    def _add(url: str):
        if url and url not in seen:
            seen.add(url)
            paths.append(url)

    # 1. From the images list
    if hasattr(unit, '_images') or hasattr(unit, 'images'):
        images_data = unit.images_list if hasattr(unit, 'images_list') else []
        try:
            import json
            raw = unit.images if isinstance(unit.images, str) else None
            if raw:
                images_data = json.loads(raw)
            elif isinstance(unit.images, list):
                images_data = unit.images
        except (json.JSONDecodeError, TypeError):
            pass
        for img in (images_data or []):
            if isinstance(img, dict):
                _add(img.get("url", "") or img.get("path", ""))

    # 2. From inline ![img](url) markers in stem and solution text
    for text_field in [unit.stem_latex or "", unit.solution_latex or ""]:
        for m in re.finditer(r'!\[img\]\(([^)]+)\)', text_field):
            _add(m.group(1))

    # 3. From sub-questions
    sub_questions = []
    try:
        import json
        raw = unit.sub_questions if isinstance(unit.sub_questions, str) else None
        if raw:
            sub_questions = json.loads(raw)
        elif isinstance(unit.sub_questions, list):
            sub_questions = unit.sub_questions
    except (json.JSONDecodeError, TypeError):
        pass

    for sq in (sub_questions or []):
        if isinstance(sq, dict):
            for img in (sq.get("images") or []):
                if isinstance(img, dict):
                    _add(img.get("url", "") or img.get("path", ""))
            for text_field in [sq.get("stem_latex", ""), sq.get("solution_latex", "")]:
                if text_field:
                    for m in re.finditer(r'!\[img\]\(([^)]+)\)', text_field):
                        _add(m.group(1))

    return paths
