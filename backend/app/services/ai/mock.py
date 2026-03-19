import asyncio
import random
from typing import Optional, List
from app.services.ai.base import AIAdapter, AIResult

_CONCLUSIONS = ["无问题", "轻微问题", "严重问题"]

_MOCK_TEMPLATES = {
    "无问题": """## 错误定位和修改建议

经过仔细审查，本题题干表述清晰，答案正确，解析逻辑严密，无明显错误。

- **题干**：表述准确，无歧义
- **答案**：与解析结论一致
- **解析**：步骤完整，推导过程正确

## 校对结论

**无问题** ✅

本题可直接通过，无需修改。

[CONCLUSION: 无问题]
""",
    "轻微问题": """## 错误定位和修改建议

本题存在轻微问题，建议修改以下内容：

- **题干第2行**：建议将"设" 改为"已知"，表述更规范
- **解析**：第3步计算结果建议补充推导细节，方便学生理解

> 修改建议：`\\text{{原文}}` → `\\text{{建议文字}}`

## 校对结论

**轻微问题** ⚠️

建议按上述意见修改后发布。

[CONCLUSION: 轻微问题]
""",
    "严重问题": """## 错误定位和修改建议

本题存在严重问题，**必须修改后才能发布**：

1. **答案错误**：根据题目条件，正确答案应为 B，而非当前标注的 C。
   - 推导：由题意得 $x > 0$，代入选项 B 验证成立，C 不满足约束条件。

2. **题干条件矛盾**：第一行条件与第三行条件存在逻辑矛盾，请重新核实题目来源。

## 校对结论

**严重问题** ❌

本题需要退回修改，建议对照原始题目重新核查。

[CONCLUSION: 严重问题]
""",
}


class MockAIAdapter(AIAdapter):
    async def proofread(
        self,
        stem_latex: str,
        answer: Optional[str],
        solution_latex: Optional[str],
        subject: Optional[str],
        round: str,
        image_paths: Optional[List[str]] = None,
        previous_ai_output: Optional[str] = None,
    ) -> AIResult:
        # Simulate AI processing delay (0.5 - 2 seconds)
        await asyncio.sleep(random.uniform(0.5, 2.0))

        # Weighted random: 60% 无问题, 30% 轻微, 10% 严重
        conclusion = random.choices(
            _CONCLUSIONS,
            weights=[60, 30, 10],
            k=1
        )[0]

        markdown = _MOCK_TEMPLATES[conclusion].format(subject=subject or "未知学科", round=round)

        return AIResult(conclusion=conclusion, markdown_output=markdown)

