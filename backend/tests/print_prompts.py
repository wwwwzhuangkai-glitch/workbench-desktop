"""
打印发送给 AI 的完整提示词（系统提示词 + 用户提示词），方便人工检查。

用法:
  cd backend
  .venv/bin/python print_prompts.py                    # 打印前 5 道题
  .venv/bin/python print_prompts.py --all               # 打印全部题目
  .venv/bin/python print_prompts.py --id 29             # 打印指定 ID 的题
  .venv/bin/python print_prompts.py --type compound     # 只打印复合题
  .venv/bin/python print_prompts.py --type single       # 只打印单题
  .venv/bin/python print_prompts.py --limit 20          # 打印前 20 道
  .venv/bin/python print_prompts.py --round 二校         # 用二校的系统提示词
  .venv/bin/python print_prompts.py --images             # 额外显示图片路径列表
  .venv/bin/python print_prompts.py --save output.txt   # 输出到文件
"""

import sys
import json
import argparse
import sqlite3
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from app.config import settings
from app.api.proofread import _build_question_text, _collect_image_paths


class DBUnit:
    """从数据库行构造的 QuestionUnit 模拟对象。"""
    def __init__(self, row):
        self.id = row["id"]
        self.unit_type = row["unit_type"]
        self.question_type = row["question_type"]
        self.subject = row["subject"]
        self.stem_latex = row["stem_latex"]
        self.answer = row["answer"]
        self.solution_latex = row["solution_latex"]
        self.primary_question_id = row["primary_question_id"]
        self.order_index = row["order_index"]
        
        # JSON fields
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


def main():
    parser = argparse.ArgumentParser(description="打印发送给 AI 的完整提示词")
    parser.add_argument("--all", action="store_true", help="打印全部题目")
    parser.add_argument("--id", type=int, help="打印指定数据库 ID 的题目")
    parser.add_argument("--type", choices=["single", "compound"], help="只打印指定类型")
    parser.add_argument("--limit", type=int, default=5, help="打印前 N 道题 (默认 5)")
    parser.add_argument("--round", default="一校", help="使用哪个校次的系统提示词 (默认 一校)")
    parser.add_argument("--images", action="store_true", help="额外显示图片路径列表")
    parser.add_argument("--save", type=str, help="保存到文件")
    args = parser.parse_args()

    db_path = Path.home() / ".workbench" / "workbench.db"
    if not db_path.exists():
        print(f"❌ 数据库不存在: {db_path}")
        sys.exit(1)

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row

    # Build query
    query = "SELECT * FROM question_units"
    params = []
    conditions = []

    if args.id:
        conditions.append("id = ?")
        params.append(args.id)
    if args.type:
        conditions.append("unit_type = ?")
        params.append(args.type)

    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    
    query += " ORDER BY id"
    
    if not args.all and not args.id:
        query += f" LIMIT {args.limit}"

    cursor = conn.cursor()
    cursor.execute(query, params)
    rows = cursor.fetchall()

    if not rows:
        print("⚠️  没有找到匹配的题目")
        sys.exit(0)

    # Get system prompt
    system_prompt = settings.get_prompt_for_round(args.round)

    output_lines = []

    def out(text=""):
        output_lines.append(text)
        print(text)

    # Print system prompt once
    out("=" * 80)
    out(f"📋 系统提示词（{args.round}）")
    out("=" * 80)
    out(system_prompt)
    out("")

    # Print each question's user prompt
    for i, row in enumerate(rows):
        unit = DBUnit(row)
        user_prompt = _build_question_text(unit)

        out("=" * 80)
        out(f"📝 题目 #{unit.id} | 类型: {unit.unit_type} | 学科: {unit.subject} | "
            f"主ID: {unit.primary_question_id} | 序号: {unit.order_index}")
        out("=" * 80)
        out(f"\n--- 用户提示词 ({len(user_prompt)} 字符) ---\n")
        out(user_prompt)

        if args.images:
            image_paths = _collect_image_paths(unit)
            if image_paths:
                out(f"\n--- 图片列表 ({len(image_paths)} 张) ---")
                for img in image_paths:
                    out(f"  📷 {img}")
            else:
                out("\n--- 图片列表: 无 ---")

        out(f"\n{'─' * 80}\n")

    # Summary
    out(f"\n📊 共打印 {len(rows)} 道题目")
    
    # Stats
    types = {}
    for row in rows:
        t = row["unit_type"]
        types[t] = types.get(t, 0) + 1
    for t, c in types.items():
        out(f"  {t}: {c} 道")

    conn.close()

    if args.save:
        with open(args.save, "w", encoding="utf-8") as f:
            f.write("\n".join(output_lines))
        print(f"\n✅ 已保存到 {args.save}")


if __name__ == "__main__":
    main()
