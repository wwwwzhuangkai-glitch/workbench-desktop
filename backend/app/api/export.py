"""Export API — Quick summary (.md), full report (.docx), and HTML preview."""
import asyncio
import os
import re as _re
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, List

from fastapi import APIRouter, BackgroundTasks, Depends, Query, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models.proofread import ProofreadTask, ProofreadResult
from app.models.question import QuestionUnit
from app.models.package import Package
from app.config import settings

router = APIRouter(prefix="/api/export", tags=["export"])


# ─── Quick Summary (.md) ───────────────────────────────────────────────────

@router.get("/summary")
async def export_summary(
    task_id: int = Query(...),
    db: AsyncSession = Depends(get_db),
    background_tasks: BackgroundTasks = BackgroundTasks(),
):
    """Export quick summary as downloadable Markdown file."""
    task, pkg, items = await _load_export_data(task_id, db)

    lines = []
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    # Header
    lines.append(f"# 📋 校对摘要 — {pkg.source_id} {pkg.subject or ''} · {task.round}")
    lines.append(f"")
    lines.append(f"- 日期：{now}")
    lines.append(f"- AI 服务：{settings.AI_PROVIDER} / {_get_model_name()}")
    lines.append(f"- 总计 {len(items)} 题")
    lines.append("")

    # Statistics
    severe = [it for it in items if it['conclusion'] == '严重问题']
    minor = [it for it in items if it['conclusion'] == '轻微问题']
    ok = [it for it in items if it['conclusion'] == '无问题']
    errors = [it for it in items if it['conclusion'] is None]

    lines.append(f"| 类别 | 数量 |")
    lines.append(f"|---|---|")
    lines.append(f"| ❌ 严重问题 | {len(severe)} |")
    lines.append(f"| ⚠️ 轻微问题 | {len(minor)} |")
    lines.append(f"| ✅ 无问题 | {len(ok)} |")
    if errors:
        lines.append(f"| ⏳ 未完成/失败 | {len(errors)} |")
    lines.append("")

    # Severe problems
    if severe:
        lines.append(f"---\n")
        lines.append(f"## ❌ 严重问题 ({len(severe)}题)\n")
        for it in severe:
            lines.extend(_format_item(it))

    # Minor problems
    if minor:
        lines.append(f"---\n")
        lines.append(f"## ⚠️ 轻微问题 ({len(minor)}题)\n")
        for it in minor:
            lines.extend(_format_item(it))

    # OK items (compact)
    if ok:
        lines.append(f"---\n")
        lines.append(f"## ✅ 无问题 ({len(ok)}题)\n")
        ids_str = ", ".join(f"#{it['index']}({it['primary_id']})" for it in ok)
        lines.append(ids_str)
        lines.append("")

    # Write to temp file
    content = "\n".join(lines)
    tmp = tempfile.NamedTemporaryFile(
        mode="w", suffix=".md", prefix=f"summary_{pkg.source_id}_",
        delete=False, encoding="utf-8",
    )
    tmp.write(content)
    tmp.close()
    background_tasks.add_task(os.unlink, tmp.name)

    filename = f"校对摘要_{pkg.source_id}_{task.round}.md"
    return FileResponse(
        tmp.name,
        media_type="text/markdown; charset=utf-8",
        filename=filename,
    )


# ─── Full Report (.docx) ──────────────────────────────────────────────────

@router.get("/report")
async def export_report(
    task_id: int = Query(...),
    filter: str = Query("all"),  # all | severe | minor | severe,minor
    db: AsyncSession = Depends(get_db),
    background_tasks: BackgroundTasks = BackgroundTasks(),
):
    """Export full report as Word document via Pandoc."""
    task, pkg, items = await _load_export_data(task_id, db)

    # Apply filter
    filter_set = set(filter.split(",")) if filter != "all" else None
    conclusion_map = {"severe": "严重问题", "minor": "轻微问题", "ok": "无问题"}

    if filter_set:
        allowed = {conclusion_map.get(f, f) for f in filter_set}
        items = [it for it in items if it['conclusion'] in allowed]

    if not items:
        raise HTTPException(status_code=400, detail="No items match the filter")

    # Build markdown for Pandoc
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = []
    lines.append(f"---")
    lines.append(f"title: \"校对报告 — {pkg.source_id} · {task.round}\"")
    lines.append(f"date: \"{now}\"")
    lines.append(f"---\n")

    lines.append(f"# 校对报告\n")
    lines.append(f"- 题包：{pkg.source_id}")
    lines.append(f"- 学科：{pkg.subject or '未知'}")
    lines.append(f"- 校次：{task.round}")
    lines.append(f"- 导出时间：{now}")
    lines.append(f"- 筛选条件：{filter if filter != 'all' else '全部'}")
    lines.append(f"- 共 {len(items)} 题\n")

    for it in items:
        lines.extend(_format_item_full(it))

    md_content = "\n".join(lines)

    # Write temp markdown
    md_tmp = tempfile.NamedTemporaryFile(
        mode="w", suffix=".md", delete=False, encoding="utf-8",
    )
    md_tmp.write(md_content)
    md_tmp.close()

    # Convert via Pandoc
    docx_path = md_tmp.name.replace(".md", ".docx")
    try:
        result = subprocess.run(
            ["pandoc", md_tmp.name, "-o", docx_path, "--from=markdown", "--to=docx"],
            capture_output=True, text=True, timeout=30,
        )
        if result.returncode != 0:
            raise HTTPException(
                status_code=500,
                detail=f"Pandoc error: {result.stderr[:300]}",
            )
    except FileNotFoundError:
        raise HTTPException(
            status_code=500,
            detail="Pandoc not installed. Run: brew install pandoc",
        )

    background_tasks.add_task(os.unlink, md_tmp.name)
    background_tasks.add_task(os.unlink, docx_path)

    filter_label = f"_{filter}" if filter != "all" else ""
    filename = f"校对报告_{pkg.source_id}_{task.round}{filter_label}.docx"
    return FileResponse(
        docx_path,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=filename,
    )

# ─── HTML Preview (browser print-to-PDF) ──────────────────────────────────

@router.get("/preview")
async def export_preview(
    task_id: int = Query(...),
    filter: str = Query("all"),
    db: AsyncSession = Depends(get_db),
):
    """Export report as styled HTML — open in browser, then print to PDF."""
    from fastapi.responses import HTMLResponse

    task, pkg, items = await _load_export_data(task_id, db)

    # Apply filter
    if filter != "all":
        filter_set = set(filter.split(","))
        conclusion_map = {"severe": "严重问题", "minor": "轻微问题", "ok": "无问题"}
        allowed = {conclusion_map.get(f, f) for f in filter_set}
        items = [it for it in items if it['conclusion'] in allowed]

    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    emoji = {"严重问题": "❌", "轻微问题": "⚠️", "无问题": "✅"}

    body_parts = []
    body_parts.append(f"<h1>校对报告 — {pkg.source_id} · {task.round}</h1>")
    body_parts.append(f"<p class='meta'>学科：{pkg.subject or '未知'} | 导出：{now} | 共 {len(items)} 题</p>")

    # Stats bar
    severe_n = sum(1 for it in items if it['conclusion'] == '严重问题')
    minor_n = sum(1 for it in items if it['conclusion'] == '轻微问题')
    ok_n = sum(1 for it in items if it['conclusion'] == '无问题')
    body_parts.append(f"""
    <div class="stats">
        <span class="stat severe">❌ 严重 {severe_n}</span>
        <span class="stat minor">⚠️ 轻微 {minor_n}</span>
        <span class="stat ok">✅ 无问题 {ok_n}</span>
    </div>""")

    for it in items:
        c = it['conclusion'] or '未知'
        c_class = {'严重问题': 'severe', '轻微问题': 'minor', '无问题': 'ok'}.get(c, '')
        body_parts.append(f"<div class='item {c_class}'>")
        body_parts.append(f"<h2>{emoji.get(c, '❓')} #{it['index']} {it['primary_id']}</h2>")
        body_parts.append(f"<p class='conclusion'>AI 结论：<strong>{c}</strong></p>")
        if it['ai_output']:
            ai_html = _md_to_html(it['ai_output'])
            body_parts.append(f"<div class='ai-output'>{ai_html}</div>")
        if it['human_note']:
            body_parts.append(f"<div class='human-note'>📝 {it['human_note']}</div>")
        body_parts.append("</div>")

    html = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>校对报告 — {pkg.source_id} · {task.round}</title>
<style>
  @media print {{ .no-print {{ display: none; }} }}
  body {{ font-family: -apple-system, 'PingFang SC', sans-serif; max-width: 800px; margin: 0 auto; padding: 20px; color: #1a1a1a; }}
  h1 {{ font-size: 22px; border-bottom: 2px solid #333; padding-bottom: 8px; }}
  .meta {{ color: #666; font-size: 13px; }}
  .stats {{ display: flex; gap: 12px; margin: 16px 0; }}
  .stat {{ padding: 6px 14px; border-radius: 20px; font-size: 13px; font-weight: 600; }}
  .stat.severe {{ background: #fff1f0; color: #cf1322; }}
  .stat.minor {{ background: #fff7e6; color: #d46b08; }}
  .stat.ok {{ background: #f6ffed; color: #389e0d; }}
  .item {{ border: 1px solid #e8e8e8; border-radius: 8px; padding: 16px; margin: 12px 0; page-break-inside: avoid; }}
  .item.severe {{ border-left: 4px solid #cf1322; }}
  .item.minor {{ border-left: 4px solid #d46b08; }}
  .item.ok {{ border-left: 4px solid #389e0d; }}
  .item h2 {{ font-size: 16px; margin: 0 0 8px; }}
  .conclusion {{ color: #666; font-size: 13px; margin: 4px 0; }}
  .ai-output {{ background: #fafafa; padding: 12px; border-radius: 6px; margin: 8px 0; font-size: 13px; line-height: 1.7; }}
  .human-note {{ background: #e6f7ff; padding: 8px 12px; border-radius: 6px; margin-top: 8px; font-size: 13px; }}
  .print-btn {{ position: fixed; bottom: 20px; right: 20px; padding: 10px 20px; background: #1677ff; color: white; border: none; border-radius: 8px; cursor: pointer; font-size: 14px; }}
</style></head><body>
<button class="print-btn no-print" onclick="window.print()">🖨️ 打印 / 导出 PDF</button>
{"".join(body_parts)}
</body></html>"""

    return HTMLResponse(content=html)


# ─── Helpers ───────────────────────────────────────────────────────────────

async def _load_export_data(task_id: int, db: AsyncSession):
    """Load task, package, and all result+question data for export."""
    task_q = await db.execute(select(ProofreadTask).where(ProofreadTask.id == task_id))
    task = task_q.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    pkg_q = await db.execute(select(Package).where(Package.id == task.package_id))
    pkg = pkg_q.scalar_one_or_none()
    if not pkg:
        raise HTTPException(status_code=404, detail="Package not found")

    results_q = await db.execute(
        select(ProofreadResult).where(ProofreadResult.task_id == task_id)
    )
    results = results_q.scalars().all()

    items = []
    for i, r in enumerate(results, 1):
        unit_q = await db.execute(select(QuestionUnit).where(QuestionUnit.id == r.unit_id))
        unit = unit_q.scalar_one_or_none()
        if not unit:
            continue

        # Collect all IDs (primary + sub-questions)
        all_ids = [unit.primary_question_id]
        sub_ids = []
        if unit.unit_type == "compound" and unit.sub_questions:
            for sq in unit.sub_questions:
                sid = sq.get("thisid", "")
                if sid and sid != unit.primary_question_id:
                    sub_ids.append(sid)
            all_ids.extend(sub_ids)

        items.append({
            'index': i,
            'primary_id': unit.primary_question_id,
            'all_ids': all_ids,
            'sub_ids': sub_ids,
            'unit_type': unit.unit_type,
            'question_type': unit.question_type or '未知',
            'conclusion': r.ai_conclusion,
            'ai_output': r.ai_markdown_output or '',
            'human_note': r.human_note or '',
            'human_action': r.human_action,
            'retry_count': r.retry_count or 0,
            # For full report
            'stem_preview': (unit.stem_latex or '')[:200],
        })

    return task, pkg, items


def _format_item(it: dict) -> list:
    """Format a single item for quick summary (.md)."""
    lines = []
    type_label = it['question_type']
    if it['unit_type'] == 'compound':
        id_line = f"### #{it['index']} 复合题 | 主ID: {it['primary_id']}"
        if it['sub_ids']:
            id_line += f" | 子题: {', '.join(it['sub_ids'])}"
    else:
        id_line = f"### #{it['index']} {type_label} | ID: {it['primary_id']}"

    lines.append(id_line)
    lines.append("")

    if it['ai_output']:
        lines.append(it['ai_output'])
        lines.append("")

    if it['human_note']:
        lines.append(f"> 📝 **人工批注**：{it['human_note']}")
        lines.append("")

    return lines


def _format_item_full(it: dict) -> list:
    """Format a single item for full report (.docx)."""
    lines = []

    # Conclusion emoji
    emoji = {"严重问题": "❌", "轻微问题": "⚠️", "无问题": "✅"}.get(it['conclusion'] or '', '❓')

    if it['unit_type'] == 'compound':
        header = f"## #{it['index']} {emoji} 复合题 — {it['primary_id']}"
        if it['sub_ids']:
            header += f" ({', '.join(it['sub_ids'])})"
    else:
        header = f"## #{it['index']} {emoji} {it['question_type']} — {it['primary_id']}"

    lines.append(header)
    lines.append("")

    # Conclusion tag
    lines.append(f"**AI 结论**：{it['conclusion'] or '未知'}")
    if it['retry_count'] > 0:
        lines.append(f"（重试 {it['retry_count']} 次）")
    lines.append("")

    # Stem preview
    if it['stem_preview']:
        lines.append(f"**题干预览**：{it['stem_preview']}...")
        lines.append("")

    # AI output
    if it['ai_output']:
        lines.append(f"### AI 校对意见\n")
        lines.append(it['ai_output'])
        lines.append("")

    # Human note
    if it['human_note']:
        lines.append(f"### 人工批注\n")
        lines.append(it['human_note'])
        lines.append("")

    # Review status
    if it['human_action'] == 'reviewed':
        lines.append(f"✅ *已审阅并修改*\n")

    lines.append("---\n")
    return lines


def _get_model_name() -> str:
    """Get current model name for display."""
    provider = settings.AI_PROVIDER.lower()
    if provider == "gemini":
        return settings.GEMINI_MODEL
    elif provider == "tal":
        return settings.TAL_MODEL
    return provider


def _md_to_html(md: str) -> str:
    """Lightweight markdown → HTML for preview export.

    Handles: headers, bold, inline code, bullet lists, paragraphs.
    No external dependency needed.
    """
    lines = md.split("\n")
    html_parts: list[str] = []
    in_list = False

    for line in lines:
        stripped = line.strip()

        # Headers
        if stripped.startswith("### "):
            if in_list:
                html_parts.append("</ul>")
                in_list = False
            html_parts.append(f"<h4>{_inline(stripped[4:])}</h4>")
        elif stripped.startswith("## "):
            if in_list:
                html_parts.append("</ul>")
                in_list = False
            html_parts.append(f"<h3>{_inline(stripped[3:])}</h3>")
        # Bullet list
        elif stripped.startswith("- ") or stripped.startswith("* "):
            if not in_list:
                html_parts.append("<ul>")
                in_list = True
            html_parts.append(f"<li>{_inline(stripped[2:])}</li>")
        # Empty line
        elif not stripped:
            if in_list:
                html_parts.append("</ul>")
                in_list = False
        # Regular paragraph
        else:
            if in_list:
                html_parts.append("</ul>")
                in_list = False
            html_parts.append(f"<p>{_inline(stripped)}</p>")

    if in_list:
        html_parts.append("</ul>")

    return "\n".join(html_parts)


def _inline(text: str) -> str:
    """Convert inline markdown: **bold**, `code`."""
    text = _re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', text)
    text = _re.sub(r'`(.+?)`', r'<code>\1</code>', text)
    return text
