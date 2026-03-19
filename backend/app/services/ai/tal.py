"""TAL company API adapter — OpenAI-compatible endpoint with multimodal + reasoning support."""
import base64
import re
from pathlib import Path
from typing import Optional, List

import httpx

from app.services.ai.base import AIAdapter, AIResult, parse_ai_output as _parse_output
from app.config import settings


class TalAdapter(AIAdapter):
    """TAL internal AI service (OpenAI-compatible API)."""

    BASE_URL = "http://ai-service.tal.com/openai-compatible/v1/chat/completions"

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

        user_text = (
            f"学科：{subject}\n校次：{round}\n\n"
            f"题干：\n{stem_latex}\n\n"
            f"答案：{answer or '无'}\n\n"
            f"解析：\n{solution_latex or '无'}"
        )

        # Build user content parts (multimodal: text + images)
        content_parts = []

        # Add images as base64
        if image_paths:
            for img_path in image_paths:
                img_part = await self._load_image_part(img_path)
                if img_part:
                    content_parts.append(img_part)

        # Add text
        content_parts.append({"type": "text", "text": user_text})

        # Build messages
        messages = [
            {"role": "system", "content": system_prompt},
        ]

        if previous_ai_output:
            from app.config import RETRY_USER_PROMPT
            messages.extend([
                {"role": "user", "content": content_parts if len(content_parts) > 1 else user_text},
                {"role": "assistant", "content": previous_ai_output},
                {"role": "user", "content": RETRY_USER_PROMPT},
            ])
        else:
            # If multimodal (has images), use content array; otherwise plain text
            messages.append({
                "role": "user",
                "content": content_parts if len(content_parts) > 1 else user_text,
            })

        payload: dict = {
            "model": settings.TAL_MODEL,
            "messages": messages,
            "max_tokens": 4096,
        }

        # Add reasoning config if enabled
        effort = settings.TAL_REASONING_EFFORT
        if effort and effort != "disabled":
            payload["reasoning"] = {
                "mode": "enabled",
                "effort": effort,
            }

        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(
                self.BASE_URL,
                headers={
                    "api-key": settings.TAL_API_KEY,
                    "Content-Type": "application/json",
                },
                json=payload,
            )
            resp.raise_for_status()

        data = resp.json()
        output = data["choices"][0]["message"]["content"]
        return _parse_output(output)

    async def _load_image_part(self, path_or_url: str) -> Optional[dict]:
        """Load image as OpenAI vision format (base64 data URL)."""
        try:
            if path_or_url.startswith("http://") or path_or_url.startswith("https://"):
                async with httpx.AsyncClient(timeout=15) as client:
                    resp = await client.get(path_or_url)
                    resp.raise_for_status()
                    data = resp.content
                    ct = resp.headers.get("content-type", "image/png")
                    mime = ct.split(";")[0].strip()
            else:
                p = Path(path_or_url)
                if not p.is_absolute():
                    from app.config import DATA_DIR
                    p = DATA_DIR / "images" / path_or_url
                if not p.exists():
                    return None
                data = p.read_bytes()
                suffix = p.suffix.lower()
                mime_map = {
                    ".png": "image/png",
                    ".jpg": "image/jpeg",
                    ".jpeg": "image/jpeg",
                    ".webp": "image/webp",
                    ".gif": "image/gif",
                }
                mime = mime_map.get(suffix, "image/png")

            b64 = base64.b64encode(data).decode("utf-8")
            return {
                "type": "image_url",
                "image_url": {
                    "url": f"data:{mime};base64,{b64}",
                    "detail": "high",
                },
            }
        except Exception:
            return None
