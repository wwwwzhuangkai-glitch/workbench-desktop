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
        question_text: str,
        round: str,
        image_paths: Optional[List[str]] = None,
        # Multi-turn retry support
        previous_ai_output: Optional[str] = None,
    ) -> AIResult:
        system_prompt = settings.get_prompt_for_round(round)

        # Build content parts
        parts: list[types.Part] = []

        # Add images if any
        if image_paths:
            for img_path in image_paths:
                image_part = await self._load_image(img_path)
                if image_part:
                    parts.append(image_part)

        # Add the complete question text
        parts.append(types.Part.from_text(text=question_text))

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
                # Resolve local file path
                p = _resolve_local_image(path_or_url)
                if p is None or not p.exists():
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


def _resolve_local_image(path_or_url: str) -> Optional[Path]:
    """Resolve a local image path to an absolute filesystem path.

    Handles:
      - /static/images/jy307376/xxx.png  → backend/app/static/images/jy307376/xxx.png
      - img307376/xxx.png                → ~/.workbench/images/img307376/xxx.png
      - /absolute/path/to/file.png       → as-is
    """
    if path_or_url.startswith("/static/"):
        # gemini.py is at app/services/ai/gemini.py
        # .parent = app/services/ai/
        # .parent.parent = app/services/
        # .parent.parent.parent = app/
        app_dir = Path(__file__).parent.parent.parent
        return app_dir / path_or_url.lstrip("/")

    p = Path(path_or_url)
    if p.is_absolute():
        return p

    # Relative path — try under DATA_DIR/images
    from app.config import DATA_DIR
    return DATA_DIR / "images" / path_or_url
