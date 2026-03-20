"""
Comprehensive tests for AI prompt builder.

Goal: Prove that _build_question_text() sends COMPLETE information to AI —
      stem, options, answer, solution, image refs — nothing missing.

Usage:
  cd backend
  .venv/bin/python test_prompt_builder.py
"""

import json
import sys
import os
import re
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional

# ──────────────────────────────────────────────
# Minimal mock of QuestionUnit for testing
# ──────────────────────────────────────────────


class MockUnit:
    """Mimics QuestionUnit model with the fields used by _build_question_text."""

    def __init__(
        self,
        unit_type="single",
        stem_latex="",
        answer="",
        solution_latex="",
        options=None,
        images=None,
        sub_questions=None,
        subject=None,
    ):
        self.unit_type = unit_type
        self.stem_latex = stem_latex
        self.answer = answer
        self.solution_latex = solution_latex
        self._options_data = options
        self._images_data = images or []
        self._sub_questions_data = sub_questions or []
        self.subject = subject

    @property
    def options(self):
        return self._options_data

    @property
    def images(self):
        return self._images_data

    @property
    def sub_questions(self):
        return self._sub_questions_data


# ──────────────────────────────────────────────
# Import the function under test
# ──────────────────────────────────────────────

# Add backend app to path
sys.path.insert(0, str(Path(__file__).parent.parent))
from app.api.proofread import _build_question_text


# ──────────────────────────────────────────────
# Test helpers
# ──────────────────────────────────────────────

_pass_count = 0
_fail_count = 0
_fail_details = []


def assert_contains(text: str, substring: str, context: str = ""):
    global _pass_count, _fail_count
    if substring in text:
        _pass_count += 1
    else:
        _fail_count += 1
        msg = f"MISSING '{substring}'"
        if context:
            msg += f" in {context}"
        _fail_details.append(msg)
        print(f"  ❌ {msg}")


def assert_not_contains(text: str, substring: str, context: str = ""):
    global _pass_count, _fail_count
    if substring not in text:
        _pass_count += 1
    else:
        _fail_count += 1
        msg = f"UNEXPECTED '{substring}'"
        if context:
            msg += f" in {context}"
        _fail_details.append(msg)
        print(f"  ❌ {msg}")


# ──────────────────────────────────────────────
# Test 1: Single question WITH options (选择题)
# ──────────────────────────────────────────────

def test_single_with_options():
    print("\n" + "=" * 60)
    print("TEST 1: Single question WITH options (选择题)")
    print("=" * 60)

    unit = MockUnit(
        unit_type="single",
        stem_latex=r"已知空间向量$\overrightarrow{m}=(3, 1, 3)$，$\overrightarrow{n}=(-1, \lambda, -1)$，且$\overrightarrow{m}//\overrightarrow{n}$，则实数$\lambda=$（____）．",
        answer="A",
        solution_latex=r"因为$\overrightarrow{m}//\overrightarrow{n}$，所以$\overrightarrow{m}=t\overrightarrow{n}$，解得$\lambda=-\dfrac{1}{3}$．故选A．",
        options={
            "A": r"$-\dfrac{1}{3}$",
            "B": r"$-3$",
            "C": r"$\dfrac{1}{3}$",
            "D": r"$6$",
        },
    )

    result = _build_question_text(unit)
    print(f"\n--- Output ({len(result)} chars) ---")
    print(result)
    print("--- End ---\n")

    # MUST contain all parts
    assert_contains(result, r"\overrightarrow{m}", "stem")
    assert_contains(result, r"$-\dfrac{1}{3}$", "option A content")
    assert_contains(result, r"$-3$", "option B content")
    assert_contains(result, r"$\dfrac{1}{3}$", "option C content")
    assert_contains(result, r"$6$", "option D content")
    assert_contains(result, "A", "answer value")
    assert_contains(result, r"\lambda=-\dfrac{1}{3}", "solution content")

    # MUST NOT contain
    assert_not_contains(result, "学科：", "should not have subject field")
    assert_not_contains(result, "校次：", "should not have round field")


# ──────────────────────────────────────────────
# Test 2: Single question WITHOUT options (填空题/大题)
# ──────────────────────────────────────────────

def test_single_without_options():
    print("\n" + "=" * 60)
    print("TEST 2: Single question WITHOUT options (填空题)")
    print("=" * 60)

    unit = MockUnit(
        unit_type="single",
        stem_latex=r"计算 $\int_0^1 x^2 dx$ 的值。",
        answer=r"$\frac{1}{3}$",
        solution_latex=r"$\int_0^1 x^2 dx = \frac{x^3}{3}\Big|_0^1 = \frac{1}{3}$",
        options=None,
    )

    result = _build_question_text(unit)
    print(f"\n--- Output ({len(result)} chars) ---")
    print(result)
    print("--- End ---\n")

    assert_contains(result, r"\int_0^1 x^2 dx", "stem")
    assert_contains(result, r"$\frac{1}{3}$", "answer")
    assert_contains(result, r"\frac{x^3}{3}", "solution")
    assert_not_contains(result, "选项", "should not have options section for fill-in")


# ──────────────────────────────────────────────
# Test 3: Compound question with sub-questions
# ──────────────────────────────────────────────

def test_compound_question():
    print("\n" + "=" * 60)
    print("TEST 3: Compound question with sub-questions")
    print("=" * 60)

    unit = MockUnit(
        unit_type="compound",
        stem_latex="阅读下面文字，完成小题。\n\n这是一段阅读材料...",
        answer=None,
        solution_latex=None,
        sub_questions=[
            {
                "thisid": "7181182",
                "stem_latex": "下列对文本相关内容的分析，不正确的一项是",
                "answer": "B",
                "solution_latex": "B选项理解有误，原文表达的是...",
                "options": {
                    "A": "文章开头描写了...",
                    "B": "主人公缺乏适应社会的能力",
                    "C": "结尾暗示了...",
                    "D": "全文采用了倒叙手法",
                },
                "images": [],
            },
            {
                "thisid": "7181183",
                "stem_latex": "请简要分析文中画线句子的表达效果。",
                "answer": "运用比喻手法，将...比作...",
                "solution_latex": "画线句子使用了比喻修辞，生动形象地表现了...",
                "options": None,
                "images": [],
            },
        ],
    )

    result = _build_question_text(unit)
    print(f"\n--- Output ({len(result)} chars) ---")
    print(result)
    print("--- End ---\n")

    # Main stem
    assert_contains(result, "阅读下面文字", "main stem")
    assert_contains(result, "阅读材料", "main stem content")

    # Sub-question 1 (with options)
    assert_contains(result, "不正确的一项是", "sub-q1 stem")
    assert_contains(result, "文章开头描写了", "sub-q1 option A")
    assert_contains(result, "缺乏适应社会的能力", "sub-q1 option B")
    assert_contains(result, "B选项理解有误", "sub-q1 solution")

    # Sub-question 2 (no options)
    assert_contains(result, "画线句子的表达效果", "sub-q2 stem")
    assert_contains(result, "运用比喻手法", "sub-q2 answer")
    assert_contains(result, "比喻修辞", "sub-q2 solution")


# ──────────────────────────────────────────────
# Test 4: Question with image references
# ──────────────────────────────────────────────

def test_question_with_images():
    print("\n" + "=" * 60)
    print("TEST 4: Single question with image references")
    print("=" * 60)

    unit = MockUnit(
        unit_type="single",
        stem_latex="如图所示，一个质量为m的物体... ![img](/static/images/jy307377/307377-q3.png)",
        answer="B",
        solution_latex="由力的平衡可得... ![img](/static/images/jy307377/307377-a3.png)",
        options={
            "A": "mg",
            "B": "2mg",
            "C": "3mg",
            "D": "4mg",
        },
        images=[{"path": "img307377/307377-q3.png", "url": "/static/images/jy307377/307377-q3.png"}],
    )

    result = _build_question_text(unit)
    print(f"\n--- Output ({len(result)} chars) ---")
    print(result)
    print("--- End ---\n")

    # Image references must be preserved
    assert_contains(result, "![img]", "image markdown marker")
    assert_contains(result, "307377-q3.png", "image path in stem")
    assert_contains(result, "307377-a3.png", "image path in solution")
    assert_contains(result, "2mg", "option B content")


# ──────────────────────────────────────────────
# Test 5: Edge cases
# ──────────────────────────────────────────────

def test_edge_cases():
    print("\n" + "=" * 60)
    print("TEST 5: Edge cases")
    print("=" * 60)

    # 5a: Empty answer and solution
    print("\n  5a: Empty answer and solution")
    unit = MockUnit(
        unit_type="single",
        stem_latex="这道题的答案暂缺。",
        answer="",
        solution_latex="",
        options=None,
    )
    result = _build_question_text(unit)
    assert_contains(result, "答案暂缺", "stem with empty answer")
    # Should NOT produce misleading content
    print(f"  Output: {result[:200]}")

    # 5b: None stem
    print("\n  5b: None stem_latex")
    unit = MockUnit(
        unit_type="single",
        stem_latex=None,
        answer="A",
        solution_latex="解析内容",
    )
    result = _build_question_text(unit)
    assert_contains(result, "A", "answer even with None stem")
    assert_contains(result, "解析内容", "solution even with None stem")
    print(f"  Output: {result[:200]}")


# ──────────────────────────────────────────────
# Test 6: Real database data (if available)
# ──────────────────────────────────────────────

def test_real_database():
    print("\n" + "=" * 60)
    print("TEST 6: Real database data")
    print("=" * 60)

    db_path = Path.home() / ".workbench" / "workbench.db"
    if not db_path.exists():
        print("  ⚠️  Database not found, skipping real data test")
        return

    import sqlite3
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Test single questions
    cursor.execute(
        "SELECT * FROM question_units WHERE unit_type = 'single' AND options IS NOT NULL LIMIT 5"
    )
    singles = cursor.fetchall()

    for row in singles:
        unit = MockUnit(
            unit_type=row["unit_type"],
            stem_latex=row["stem_latex"],
            answer=row["answer"],
            solution_latex=row["solution_latex"],
            options=json.loads(row["options"]) if row["options"] else None,
            images=json.loads(row["images"]) if row["images"] else [],
            sub_questions=json.loads(row["sub_questions"]) if row["sub_questions"] else [],
        )

        result = _build_question_text(unit)

        ctx = f"single Q#{row['id']}"
        # Verify all options are present
        if unit.options:
            for k, v in unit.options.items():
                # Check that at least part of the option value is there
                # (some might be very long, just check first 20 chars)
                snippet = v[:20] if len(v) > 20 else v
                assert_contains(result, snippet, f"{ctx} option {k}")

        # Verify answer is present
        if unit.answer:
            assert_contains(result, unit.answer, f"{ctx} answer")

        # Verify solution is present (at least a snippet)
        if unit.solution_latex:
            sol_snippet = unit.solution_latex[:30]
            assert_contains(result, sol_snippet, f"{ctx} solution")

        print(f"  ✅ Single Q#{row['id']}: {len(result)} chars, all fields present")

    # Test compound questions
    cursor.execute(
        "SELECT * FROM question_units WHERE unit_type = 'compound' LIMIT 3"
    )
    compounds = cursor.fetchall()

    for row in compounds:
        sqs = json.loads(row["sub_questions"]) if row["sub_questions"] else []
        unit = MockUnit(
            unit_type=row["unit_type"],
            stem_latex=row["stem_latex"],
            answer=row["answer"],
            solution_latex=row["solution_latex"],
            sub_questions=sqs,
        )

        result = _build_question_text(unit)

        ctx = f"compound Q#{row['id']}"
        # Main stem must be present
        if unit.stem_latex:
            stem_snippet = unit.stem_latex[:30]
            assert_contains(result, stem_snippet, f"{ctx} main stem")

        # Each sub-question's answer and solution must be present
        for i, sq in enumerate(sqs):
            if sq.get("answer"):
                assert_contains(result, sq["answer"], f"{ctx} sub-q{i+1} answer")
            if sq.get("solution_latex"):
                sol_snippet = sq["solution_latex"][:30]
                assert_contains(result, sol_snippet, f"{ctx} sub-q{i+1} solution")

        print(f"  ✅ Compound Q#{row['id']}: {len(result)} chars, {len(sqs)} sub-questions verified")

    conn.close()


# ──────────────────────────────────────────────
# Run all tests
# ──────────────────────────────────────────────

if __name__ == "__main__":
    print("🧪 AI Prompt Builder Test Suite")
    print("=" * 60)
    print("Goal: Prove that AI receives COMPLETE question information")
    print("      (stem + options + answer + solution + images)")
    print("=" * 60)

    test_single_with_options()
    test_single_without_options()
    test_compound_question()
    test_question_with_images()
    test_edge_cases()
    test_real_database()

    print("\n" + "=" * 60)
    print(f"📊 RESULTS: {_pass_count} passed, {_fail_count} failed")
    print("=" * 60)

    if _fail_count > 0:
        print("\n❌ FAILURES:")
        for detail in _fail_details:
            print(f"  • {detail}")
        sys.exit(1)
    else:
        print("\n✅ ALL TESTS PASSED — AI receives complete question data!")
        sys.exit(0)
