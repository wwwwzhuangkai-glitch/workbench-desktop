"""Direct LLM adapter — OpenAI / Anthropic compatible endpoints.

Model names are read from settings to avoid hardcoding.
Images are not supported in this adapter (use Gemini or TAL for multimodal).
"""
from typing import Optional, List

import httpx
from app.services.ai.base import AIAdapter, AIResult, parse_ai_output as _parse_output
from app.config import settings


class DirectLLMAdapter(AIAdapter):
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
        system_prompt = settings.get_prompt_for_round(round)

        user_content = (
            f"学科：{subject}\n校次：{round}\n\n"
            f"题干：\n{stem_latex}\n\n"
            f"答案：{answer or '无'}\n\n"
            f"解析：\n{solution_latex or '无'}"
        )

        if settings.AI_PROVIDER == "claude":
            return await self._call_claude(system_prompt, user_content, previous_ai_output)
        return await self._call_openai(system_prompt, user_content, previous_ai_output)

    async def _call_claude(self, system_prompt: str, user_content: str, previous: Optional[str] = None) -> AIResult:
        messages = [{"role": "user", "content": user_content}]
        if previous:
            from app.config import RETRY_USER_PROMPT
            messages = [
                {"role": "user", "content": user_content},
                {"role": "assistant", "content": previous},
                {"role": "user", "content": RETRY_USER_PROMPT},
            ]

        model = getattr(settings, 'CLAUDE_MODEL', 'claude-sonnet-4-6')
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": settings.ANTHROPIC_API_KEY,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json={
                    "model": model,
                    "max_tokens": 2048,
                    "system": system_prompt,
                    "messages": messages,
                },
            )
            resp.raise_for_status()
        output = resp.json()["content"][0]["text"]
        return _parse_output(output)

    async def _call_openai(self, system_prompt: str, user_content: str, previous: Optional[str] = None) -> AIResult:
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ]
        if previous:
            from app.config import RETRY_USER_PROMPT
            messages.extend([
                {"role": "assistant", "content": previous},
                {"role": "user", "content": RETRY_USER_PROMPT},
            ])

        model = getattr(settings, 'OPENAI_MODEL', 'gpt-4o')
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                json={
                    "model": model,
                    "messages": messages,
                },
            )
            resp.raise_for_status()
        output = resp.json()["choices"][0]["message"]["content"]
        return _parse_output(output)
