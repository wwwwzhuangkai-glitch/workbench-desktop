"""Gemini adapter — Google Generative AI with multimodal (text + image) support."""
import base64
import re
from pathlib import Path
from typing import Optional, List

import httpx
from google import genai
from google.genai import types

from app.services.ai.base import AIAdapter, AIResult, parse_ai_output as _parse_output
from app.config import settings


class GeminiAdapter(AIAdapter):
    async def proofread(
        self,
        stem_latex: str,
        answer: Optional[str],
        solution_latex: Optional[str],
        subject: Optional[str],
        round: str,
        image_paths: Optional[List[str]] = None,
        # Multi-turn retry support
        previous_ai_output: Optional[str] = None,
    ) -> AIResult:
        system_prompt = settings.get_prompt_for_round(round)

        user_text = (
            f"学科：{subject}\n校次：{round}\n\n"
            f"题干：\n{stem_latex}\n\n"
            f"答案：{answer or '无'}\n\n"
            f"解析：\n{solution_latex or '无'}"
        )

        # Build content parts
        parts: list[types.Part] = []

        # Add images if any
        if image_paths:
            for img_path in image_paths:
                image_part = await self._load_image(img_path)
                if image_part:
                    parts.append(image_part)

        # Add text
        parts.append(types.Part.from_text(text=user_text))

        # Build messages
        if previous_ai_output:
            # Multi-turn: include previous AI output for self-review
            from app.config import RETRY_USER_PROMPT
            contents = [
                types.Content(role="user", parts=parts),
                types.Content(role="model", parts=[types.Part.from_text(text=previous_ai_output)]),
                types.Content(role="user", parts=[types.Part.from_text(text=RETRY_USER_PROMPT)]),
            ]
        else:
            contents = [types.Content(role="user", parts=parts)]

        client = genai.Client(api_key=settings.GEMINI_API_KEY)

        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                max_output_tokens=2048,
                temperature=0.1,
            ),
        )

        output = response.text or ""
        return _parse_output(output)

    async def _load_image(self, path_or_url: str) -> Optional[types.Part]:
        """Load an image from local path or URL into a Gemini Part."""
        try:
            if path_or_url.startswith("http://") or path_or_url.startswith("https://"):
                async with httpx.AsyncClient(timeout=15) as client:
                    resp = await client.get(path_or_url)
                    resp.raise_for_status()
                    data = resp.content
                    # Guess mime type
                    ct = resp.headers.get("content-type", "image/png")
                    mime = ct.split(";")[0].strip()
            else:
                # Local file path — may be relative to static dir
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

            return types.Part.from_bytes(data=data, mime_type=mime)

        except Exception:
            return None
