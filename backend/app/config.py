import sys
import json
from pathlib import Path
from typing import List

DATA_DIR = Path.home() / ".workbench"
DATA_DIR.mkdir(parents=True, exist_ok=True)
SETTINGS_FILE = DATA_DIR / "settings.json"

# ── Default prompts per round ────────────────────────────────────────────────

DEFAULT_PROMPT_ROUND_1 = """你是一位高中教研试题校对专家，正在进行【一校】。
一校的核心目标是检查 **实质性错误** ，包括：

1. 科学性错误：概念、定理、公式使用是否正确
2. 答案正确性：给定答案是否确实是正确答案
3. 解析逻辑：推导过程是否严密，是否存在跳步或逻辑漏洞
4. 题干歧义：是否存在多解、条件不足、表述不清等导致无法唯一作答的情况
5. 图文一致性：题目描述与配图是否一致（若有配图）

请重点关注内容正确性，排版和格式问题不在一校范围内。"""

DEFAULT_PROMPT_ROUND_2 = """你是一位高中教研试题校对专家，正在进行【二校】。
二校的核心目标是检查 **录入错误和文字问题** ，包括：

1. 错别字：中文错别字、同音字混淆
2. 标点符号：中英文标点混用、缺失、多余
3. 数学符号：LaTeX 公式中的符号拼写错误、上下标遗漏
4. 选项编号：ABCD 标号是否连续、是否重复
5. 单位标注：物理量单位是否正确标注、是否遗漏
6. 数字准确：题目中的数值是否有明显的录入笔误

一校已检查过实质性错误，请不要重复一校的工作。"""

DEFAULT_PROMPT_ROUND_3 = """你是一位高中教研试题校对专家，正在进行【三校（终审）】。
三校是最终审核，请以出版级别的严格标准进行全面检查：

1. 回顾性检查：综合一校和二校可能遗漏的任何问题
2. 整体通顺性：从学生视角阅读题目，检查表述是否流畅、易懂
3. 格式规范性：题号、选项、公式排版是否符合出版规范
4. 完整性：题干条件是否完整，解析步骤是否充分
5. 最终判定：对该题目的整体质量给出终审评价

请以极高标准严格审查，宁可多报不可漏报。"""

# ── Hardcoded suffix (not editable by teacher) ───────────────────────────────

PROMPT_SUFFIX = """

请严格按以下格式输出：

## 错误定位和修改建议
[逐条列出发现的具体问题及修改建议，或写"未发现问题"]

## 校对结论
[在此给出你的最终判定]

请在回答的最末尾，单独一行输出结论标记（必须严格使用以下三种之一）：
[CONCLUSION: 无问题]
[CONCLUSION: 轻微问题]
[CONCLUSION: 严重问题]
"""

RETRY_USER_PROMPT = """请重新审视你上一轮的校对意见。检查是否存在：
1. 误判（将正确内容判为错误）
2. 漏判（遗漏了真正的问题）
3. 结论不当（严重程度判定是否合理）

如果你认为上一轮判断正确，请维持原有结论；如果需要修正，请给出修正后的完整校对结果。
请再次输出完整校对结果，包含最终的结论标记。"""


def _load_settings() -> dict:
    if SETTINGS_FILE.exists():
        try:
            return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {}


def _save_settings(data: dict):
    SETTINGS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


class Settings:
    """Desktop app settings — persisted to ~/.workbench/settings.json."""

    def __init__(self):
        self._data = _load_settings()

    @property
    def DATABASE_URL(self) -> str:
        db_path = DATA_DIR / "workbench.db"
        return f"sqlite+aiosqlite:///{db_path}"

    @property
    def DEBUG(self) -> bool:
        return self._data.get("debug", False)

    @property
    def ALLOWED_ORIGINS(self) -> List[str]:
        return ["*"]

    @property
    def AI_PROVIDER(self) -> str:
        return self._data.get("ai_provider", "gemini")

    @property
    def DIFY_API_KEY(self) -> str:
        return self._data.get("dify_api_key", "")

    @property
    def DIFY_BASE_URL(self) -> str:
        return self._data.get("dify_base_url", "")

    @property
    def OPENAI_API_KEY(self) -> str:
        return self._data.get("openai_api_key", "")

    @property
    def ANTHROPIC_API_KEY(self) -> str:
        return self._data.get("anthropic_api_key", "")

    @property
    def GEMINI_API_KEY(self) -> str:
        return self._data.get("gemini_api_key", "")

    @property
    def GEMINI_MODEL(self) -> str:
        return self._data.get("gemini_model", "gemini-3.1-pro-preview")

    @property
    def MAX_CONCURRENT(self) -> int:
        return self._data.get("max_concurrent", 5)

    # ── TAL company API ──

    @property
    def TAL_API_KEY(self) -> str:
        return self._data.get("tal_api_key", "")

    @property
    def TAL_MODEL(self) -> str:
        return self._data.get("tal_model", "gemini-3.1-pro")

    @property
    def TAL_REASONING_EFFORT(self) -> str:
        return self._data.get("tal_reasoning_effort", "medium")

    # ── Per-round prompts ──

    @property
    def AI_PROMPT_ROUND_1(self) -> str:
        return self._data.get("ai_prompt_round_1", "") or DEFAULT_PROMPT_ROUND_1

    @property
    def AI_PROMPT_ROUND_2(self) -> str:
        return self._data.get("ai_prompt_round_2", "") or DEFAULT_PROMPT_ROUND_2

    @property
    def AI_PROMPT_ROUND_3(self) -> str:
        return self._data.get("ai_prompt_round_3", "") or DEFAULT_PROMPT_ROUND_3

    def get_prompt_for_round(self, round_name: str) -> str:
        """Return the full system prompt (editable body + hardcoded suffix)."""
        if round_name == "二校":
            body = self.AI_PROMPT_ROUND_2
        elif round_name == "三校":
            body = self.AI_PROMPT_ROUND_3
        else:
            body = self.AI_PROMPT_ROUND_1
        return body + PROMPT_SUFFIX

    def update(self, patch: dict):
        self._data.update(patch)
        _save_settings(self._data)

    def to_dict(self) -> dict:
        return {
            "ai_provider": self.AI_PROVIDER,
            "dify_api_key": self.DIFY_API_KEY,
            "dify_base_url": self.DIFY_BASE_URL,
            "openai_api_key": self.OPENAI_API_KEY,
            "anthropic_api_key": self.ANTHROPIC_API_KEY,
            "gemini_api_key": self.GEMINI_API_KEY,
            "gemini_model": self.GEMINI_MODEL,
            "max_concurrent": self.MAX_CONCURRENT,
            "tal_api_key": self.TAL_API_KEY,
            "tal_model": self.TAL_MODEL,
            "tal_reasoning_effort": self.TAL_REASONING_EFFORT,
            "ai_prompt_round_1": self.AI_PROMPT_ROUND_1,
            "ai_prompt_round_2": self.AI_PROMPT_ROUND_2,
            "ai_prompt_round_3": self.AI_PROMPT_ROUND_3,
        }

    def reload(self):
        self._data = _load_settings()


settings = Settings()
