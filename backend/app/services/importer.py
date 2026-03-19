"""
ZIP importer service.

Flow:
  1. Extract zip to temp directory
  2. Find sXXXXXX.txt (questions) and answerXXXXXX.txt (answers)
  3. Parse both files, merge answers into units
  4. Copy images to static/images/{source_id}/
  5. Replace image references in text with resolved URLs
  6. Write Package + QuestionUnit rows to DB
"""

import os
import re
import shutil
import zipfile
import tempfile
from pathlib import Path
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.package import Package
from app.models.question import QuestionUnit
from app.services.parser import parse_question_file, parse_answer_file, ParsedUnit, SubQuestion

STATIC_IMAGES_DIR = Path(__file__).parent.parent / "static" / "images"
STATIC_IMAGES_DIR.mkdir(parents=True, exist_ok=True)


async def import_zip(zip_path: str, db: AsyncSession) -> Package:
    """Import a zip package into the database. Returns the created Package."""
    with tempfile.TemporaryDirectory() as tmpdir:
        with zipfile.ZipFile(zip_path, 'r') as zf:
            zf.extractall(tmpdir)

        source_id, subject, units = _process_extracted(tmpdir)

        # Check for duplicate
        existing = await db.execute(select(Package).where(Package.source_id == source_id))
        existing_pkg = existing.scalar_one_or_none()
        if existing_pkg:
            raise ValueError(f"Package {source_id} already imported (id={existing_pkg.id})")

        # Build image mapping: original_path -> static_url
        image_map = _build_image_map(tmpdir, source_id)

        pkg = Package(source_id=source_id, subject=subject, total_units=len(units))
        db.add(pkg)
        await db.flush()  # get pkg.id

        for unit in units:
            # Resolve images in the images list
            resolved_images = _resolve_image_list(unit.images, image_map)
            
            # Resolve image references in text fields
            stem = _resolve_text_images(unit.stem_latex, image_map)
            solution = _resolve_text_images(unit.solution_latex, image_map) if unit.solution_latex else None
            options = None
            if unit.options:
                options = {k: _resolve_text_images(v, image_map) for k, v in unit.options.items()}
            
            resolved_sub_questions = []
            for sq in unit.sub_questions:
                sq_options = None
                if sq.options:
                    sq_options = {k: _resolve_text_images(v, image_map) for k, v in sq.options.items()}
                sq_dict = {
                    "thisid": sq.thisid,
                    "stem_latex": _resolve_text_images(sq.stem_latex, image_map),
                    "answer": sq.answer,
                    "solution_latex": _resolve_text_images(sq.solution_latex, image_map) if sq.solution_latex else None,
                    "options": sq_options,
                    "images": _resolve_image_list(sq.images, image_map),
                }
                resolved_sub_questions.append(sq_dict)

            qu = QuestionUnit(
                package_id=pkg.id,
                primary_question_id=unit.primary_question_id,
                unit_type=unit.unit_type,
                question_type=unit.question_type,
                subject=unit.subject,
                module=unit.module,
                stem_latex=stem,
                answer=unit.answer,
                solution_latex=solution,
                options=options,
                images=resolved_images,
                sub_questions=resolved_sub_questions,
                order_index=unit.order_index,
            )
            db.add(qu)

        await db.commit()
        await db.refresh(pkg)
        return pkg


def _process_extracted(tmpdir: str) -> tuple:
    """Find and parse question/answer files from extracted zip directory."""
    tmppath = Path(tmpdir)

    # Find the jyXXXXXX directory (may be nested)
    jy_dirs = [d for d in tmppath.rglob("jy*") if d.is_dir()]
    if not jy_dirs:
        jy_dirs = [tmppath]

    jy_dir = jy_dirs[0]
    source_id = jy_dir.name  # e.g. jy307377

    # Find question file: sXXXXXX.txt
    q_files = list(jy_dir.glob("s*.txt"))
    a_files = list(jy_dir.glob("answer*.txt"))

    if not q_files:
        raise ValueError(f"No question file found in {jy_dir}")

    q_text = q_files[0].read_text(encoding='utf-8', errors='replace')
    subject, module, parsed_units = parse_question_file(q_text)

    # Parse answers if available
    answer_map = {}
    if a_files:
        a_text = a_files[0].read_text(encoding='utf-8', errors='replace')
        answer_map = parse_answer_file(a_text)

    # Merge answers into units
    for unit in parsed_units:
        if unit.unit_type == "single":
            ans_data = answer_map.get(unit.primary_question_id, {})
            unit.answer = ans_data.get("answer", "")
            unit.solution_latex = ans_data.get("solution", "")
        else:
            # Compound: merge into sub_questions
            for sq in unit.sub_questions:
                ans_data = answer_map.get(sq.thisid, {})
                sq.answer = ans_data.get("answer", "")
                sq.solution_latex = ans_data.get("solution", "")

    return source_id, subject, parsed_units


def _build_image_map(tmpdir: str, source_id: str) -> dict:
    """
    Scan all image files in the zip and copy them to static/images/{source_id}/.
    Returns a mapping: original_relative_path -> static_url.
    
    E.g. "img307377/307377-q3.png" -> "/static/images/jy307377/307377-q3.png"
    """
    dest_dir = STATIC_IMAGES_DIR / source_id
    dest_dir.mkdir(parents=True, exist_ok=True)
    
    image_map = {}
    tmppath = Path(tmpdir)
    
    # Find all image files (.png, .jpg, .jpeg, .gif, .svg)
    for ext in ('*.png', '*.jpg', '*.jpeg', '*.gif', '*.svg'):
        for img_file in tmppath.rglob(ext):
            # Calculate the relative path from tmpdir
            rel_path = img_file.relative_to(tmppath)
            
            # Copy to dest
            dest = dest_dir / img_file.name
            if not dest.exists():
                shutil.copy2(img_file, dest)
            
            url = f"/static/images/{source_id}/{img_file.name}"
            
            # Map multiple possible references to this file
            # 1. Full relative path: "jy307377/img307377/307377-q3.png"
            image_map[str(rel_path)] = url
            # 2. Without the jy prefix: "img307377/307377-q3.png"  
            parts = rel_path.parts
            if len(parts) > 1:
                image_map[str(Path(*parts[1:])) if parts[0].startswith('jy') else str(rel_path)] = url
            # 3. Just the filename: "307377-q3.png"
            image_map[img_file.name] = url
    
    return image_map


def _resolve_image_list(images: list, image_map: dict) -> list:
    """Resolve image paths in the images list to URLs."""
    result = []
    for img in images:
        path = img.get("path", "")
        url = image_map.get(path)
        if not url:
            # Try just the filename
            filename = Path(path).name
            url = image_map.get(filename)
        result.append({"path": path, "url": url})
    return result


def _resolve_text_images(text: str, image_map: dict) -> str:
    """
    Replace ![img](path) markers in text with resolved URLs.
    E.g. ![img](img307377/307377-q3.png) -> ![img](/static/images/jy307377/307377-q3.png)
    """
    if not text:
        return text
    
    def replace_match(m):
        path = m.group(1)
        url = image_map.get(path)
        if not url:
            # Try just filename
            filename = Path(path).name
            url = image_map.get(filename)
        if url:
            return f'![img]({url})'
        return m.group(0)  # keep original if not found
    
    return re.sub(r'!\[img\]\(([^)]+)\)', replace_match, text)
