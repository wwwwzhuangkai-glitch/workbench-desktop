from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional, List
import re


@dataclass
class AIResult:
    conclusion: str  # "无问题" | "轻微问题" | "严重问题"
    markdown_output: str  # Full markdown response from AI


def parse_ai_output(output: str) -> AIResult:
    """Shared 3-level parsing for AI conclusion — used by all adapters.

    Priority:
    1. [CONCLUSION: xxx] tag
    2. ## 校对结论 section content
    3. First occurrence in full text
    """
    # Level 1: explicit tag
    tag_match = re.search(r'\[CONCLUSION:\s*(无问题|轻微问题|严重问题)\s*\]', output)
    if tag_match:
        return AIResult(conclusion=tag_match.group(1), markdown_output=output)

    # Level 2: section header
    section_match = re.search(r'##\s*校对结论\s*\n([\s\S]*?)(?=\n##|\Z)', output)
    if section_match:
        section_text = section_match.group(1)
        for c in ["严重问题", "轻微问题", "无问题"]:
            if c in section_text:
                return AIResult(conclusion=c, markdown_output=output)

    # Level 3: anywhere in text
    for c in ["严重问题", "轻微问题", "无问题"]:
        if c in output:
            return AIResult(conclusion=c, markdown_output=output)

    return AIResult(conclusion="轻微问题", markdown_output=output)


class AIAdapter(ABC):
    @abstractmethod
    async def proofread(
        self,
        question_text: str,
        round: str,
        image_paths: Optional[List[str]] = None,
        previous_ai_output: Optional[str] = None,
    ) -> AIResult:
        """Send a question unit (text + images) to AI for proofreading.

        Args:
            question_text: Complete question text including stem, options,
                answer, and solution — built by _build_question_text().
            round: Proofreading round name ("一校"/"二校"/"三校").
            image_paths: Optional list of image paths/URLs.
            previous_ai_output: If provided, enables multi-turn retry where the AI
                reviews its own previous output.
        """
        ...
