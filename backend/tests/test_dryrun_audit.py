"""
Dry-Run 审计脚本 — 模拟 AI 校对的完整发送流程，不调 API。

对数据库中每一道题执行：
  1. _build_question_text() → 构建用户提示词文本
  2. _collect_image_paths() → 收集图片路径
  3. 检查文本完整性（【题干】【答案】【解析】等标记）
  4. 检查每张图片是否真实存在于磁盘
  5. 汇报：总题数、带图题数、缺图数、文本异常数

用法:
  cd backend
  .venv/bin/python test_dryrun_audit.py
"""

import sys
import json
import sqlite3
import re
from pathlib import Path
from dataclasses import dataclass, field

sys.path.insert(0, str(Path(__file__).parent.parent))
from app.api.proofread import _build_question_text, _collect_image_paths
from app.config import settings, DATA_DIR

STATIC_IMAGES_DIR = Path(__file__).parent.parent / "app" / "static" / "images"


# ── Mock unit from DB row ──────────────────────────────────────────────────

class DBUnit:
    def __init__(self, row):
        self.id = row["id"]
        self.unit_type = row["unit_type"]
        self.question_type = row["question_type"]
        self.subject = row["subject"]
        self.primary_question_id = row["primary_question_id"]
        self.stem_latex = row["stem_latex"]
        self.answer = row["answer"]
        self.solution_latex = row["solution_latex"]
        self._options = json.loads(row["options"]) if row["options"] else None
        self._images = json.loads(row["images"]) if row["images"] else []
        self._sub_questions = json.loads(row["sub_questions"]) if row["sub_questions"] else []

    @property
    def options(self):
        return self._options

    @property
    def images(self):
        return self._images

    @property
    def sub_questions(self):
        return self._sub_questions


# ── Image file existence checker ───────────────────────────────────────────

def check_image_exists(img_path: str) -> bool:
    """Check if an image path resolves to a real file on disk."""
    if img_path.startswith("http://") or img_path.startswith("https://"):
        return True  # URL — can't check locally, assume OK

    if img_path.startswith("/static/images/"):
        # Convert to absolute path
        abs_path = Path(__file__).parent.parent / "app" / img_path.lstrip("/")
    else:
        p = Path(img_path)
        if not p.is_absolute():
            abs_path = DATA_DIR / "images" / img_path
        else:
            abs_path = p

    return abs_path.exists()


# ── Main audit ─────────────────────────────────────────────────────────────

def main():
    db_path = Path.home() / ".workbench" / "workbench.db"
    if not db_path.exists():
        print(f"❌ 数据库不存在: {db_path}")
        sys.exit(1)

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM question_units ORDER BY id")
    rows = cursor.fetchall()
    conn.close()

    print(f"🔍 Dry-Run 审计：模拟发送 {len(rows)} 道题给 AI")
    print(f"   数据库: {db_path}")
    print(f"   图片目录: {STATIC_IMAGES_DIR}")
    print("=" * 70)

    # Counters
    total = len(rows)
    by_subject = {}
    text_issues = []      # Questions with text problems
    image_issues = []     # Questions with missing images
    questions_with_images = 0
    total_images = 0
    total_images_found = 0
    total_images_missing = 0

    for row in rows:
        unit = DBUnit(row)
        subj = unit.subject or "未知"

        if subj not in by_subject:
            by_subject[subj] = {"total": 0, "ok": 0, "text_issue": 0, "img_issue": 0, "with_images": 0}
        by_subject[subj]["total"] += 1

        # ── Step 1: Build text ──
        question_text = _build_question_text(unit)
        text_ok = True
        issues = []

        # Check: must have 【题干】 or 【主干题干】
        if "【题干】" not in question_text and "【主干题干】" not in question_text:
            issues.append("缺少【题干】标记")
            text_ok = False

        # Check: if has answer, must appear
        if unit.unit_type == "single":
            if unit.answer and unit.answer not in question_text:
                issues.append(f"答案 '{unit.answer}' 未出现在文本中")
                text_ok = False
            if unit.solution_latex and unit.solution_latex[:20] not in question_text:
                issues.append("解析内容未出现在文本中")
                text_ok = False
            if unit.options:
                for k, v in unit.options.items():
                    if v[:15] not in question_text:
                        issues.append(f"选项{k}内容未出现")
                        text_ok = False
                        break
        else:
            # Compound: check each sub-question
            for i, sq in enumerate(unit.sub_questions):
                if sq.get("answer") and sq["answer"] not in question_text:
                    issues.append(f"子题{i+1}答案 '{sq['answer']}' 未出现")
                    text_ok = False
                    break

        if not text_ok:
            text_issues.append((unit.id, subj, unit.unit_type, issues))
            by_subject[subj]["text_issue"] += 1

        # ── Step 2: Collect and verify images ──
        image_paths = _collect_image_paths(unit)
        if image_paths:
            questions_with_images += 1
            by_subject[subj]["with_images"] += 1

        for img_path in image_paths:
            total_images += 1
            if check_image_exists(img_path):
                total_images_found += 1
            else:
                total_images_missing += 1
                image_issues.append((unit.id, subj, img_path))
                by_subject[subj]["img_issue"] = by_subject[subj].get("img_issue", 0) + 1

        if text_ok and not any(not check_image_exists(p) for p in image_paths):
            by_subject[subj]["ok"] += 1

    # ── Report ──

    print("\n📊 学科汇总")
    print("-" * 70)
    print(f"{'学科':<10} {'总题数':>6} {'带图':>6} {'文本OK':>8} {'文本异常':>8} {'缺图':>6}")
    print("-" * 70)
    for subj in sorted(by_subject.keys()):
        s = by_subject[subj]
        ok = s["total"] - s["text_issue"]
        print(f"{subj:<10} {s['total']:>6} {s['with_images']:>6} {ok:>8} {s['text_issue']:>8} {s['img_issue']:>6}")
    print("-" * 70)
    print(f"{'合计':<10} {total:>6} {questions_with_images:>6} {total - len(text_issues):>8} {len(text_issues):>8} {total_images_missing:>6}")

    print(f"\n📷 图片统计")
    print(f"   带图的题目: {questions_with_images} / {total}")
    print(f"   总图片数: {total_images}")
    print(f"   找到文件: {total_images_found}")
    print(f"   缺失文件: {total_images_missing}")

    # Detail: text issues
    if text_issues:
        print(f"\n⚠️  文本异常详情 ({len(text_issues)} 道题):")
        for qid, subj, qtype, issues in text_issues[:20]:
            print(f"   Q#{qid} [{subj}] ({qtype}): {'; '.join(issues)}")
        if len(text_issues) > 20:
            print(f"   ... 还有 {len(text_issues) - 20} 道未显示")

    # Detail: missing images
    if image_issues:
        print(f"\n❌ 缺失图片详情 ({len(image_issues)} 张):")
        for qid, subj, path in image_issues[:20]:
            print(f"   Q#{qid} [{subj}]: {path}")
        if len(image_issues) > 20:
            print(f"   ... 还有 {len(image_issues) - 20} 张未显示")

    # Final verdict
    print("\n" + "=" * 70)
    if not text_issues and not image_issues:
        print("✅ 全部通过！所有题目的文本和图片都完整，可以安心发给 AI。")
    else:
        total_problems = len(text_issues) + len(image_issues)
        print(f"⚠️  发现 {total_problems} 个问题需要关注。")
    print("=" * 70)

    sys.exit(1 if text_issues or image_issues else 0)


if __name__ == "__main__":
    main()
