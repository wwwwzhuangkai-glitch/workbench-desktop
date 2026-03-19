"""
Dify Workflow adapter.

Flow:
  1. For each image, upload to Dify via POST /v1/files/upload
  2. Call POST /v1/workflows/run with text prompt + file references
  3. Parse the output for conclusion (无问题/轻微问题/严重问题)
"""

import os
from pathlib import Path
from typing import Optional, List

import httpx
from app.services.ai.base import AIAdapter, AIResult, parse_ai_output
from app.config import settings

STATIC_DIR = Path(__file__).parent.parent.parent / "static" / "images"


class DifyAdapter(AIAdapter):
    async def proofread(
        self,
        stem_latex: str,
        answer: Optional[str],
        solution_latex: Optional[str],
        subject: Optional[str],
        round: str,
        image_paths: Optional[List[str]] = None,
    ) -> AIResult:
        prompt = (
            f"学科：{subject}\n校次：{round}\n\n"
            f"题干：\n{stem_latex}\n\n"
            f"答案：{answer or '无'}\n\n"
            f"解析：\n{solution_latex or '无'}"
        )

        headers = {"Authorization": f"Bearer {settings.DIFY_API_KEY}"}
        uploaded_files = []

        async with httpx.AsyncClient(timeout=120) as client:
            # Step 1: Upload each image to Dify
            if image_paths:
                for img_path in image_paths:
                    file_id = await self._upload_file(client, headers, img_path)
                    if file_id:
                        uploaded_files.append({
                            "type": "image",
                            "transfer_method": "local_file",
                            "upload_file_id": file_id,
                        })

            # Step 2: Run workflow with text + images
            payload = {
                "inputs": {"question": prompt},
                "response_mode": "blocking",
                "user": "workbench",
            }
            if uploaded_files:
                payload["files"] = uploaded_files

            resp = await client.post(
                f"{settings.DIFY_BASE_URL}/v1/workflows/run",
                headers=headers,
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()

        output = data.get("data", {}).get("outputs", {}).get("text", "")
        return parse_ai_output(output)

    async def _upload_file(
        self,
        client: httpx.AsyncClient,
        headers: dict,
        img_path: str,
    ) -> Optional[str]:
        """Upload a local image file to Dify, return the upload_file_id."""
        # Resolve the path: could be "/static/images/jy307377/file.png"
        if img_path.startswith("/static/images/"):
            # Convert to absolute filesystem path
            rel = img_path.replace("/static/images/", "")
            abs_path = STATIC_DIR / rel
        else:
            abs_path = Path(img_path)

        if not abs_path.exists():
            return None

        # Determine MIME type
        suffix = abs_path.suffix.lower()
        mime_map = {
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".gif": "image/gif",
            ".webp": "image/webp",
            ".svg": "image/svg+xml",
        }
        mime = mime_map.get(suffix, "image/png")

        try:
            with open(abs_path, "rb") as f:
                resp = await client.post(
                    f"{settings.DIFY_BASE_URL}/v1/files/upload",
                    headers={"Authorization": headers["Authorization"]},
                    data={"user": "workbench"},
                    files={"file": (abs_path.name, f, mime)},
                )
                resp.raise_for_status()
                return resp.json().get("id")
        except Exception:
            return None
