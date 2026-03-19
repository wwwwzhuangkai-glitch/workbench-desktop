import base64
from pathlib import Path
from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional
from app.config import settings

router = APIRouter(prefix="/api/settings", tags=["settings"])

# Path to bundled tomato test image
TOMATO_IMG = Path(__file__).parent.parent / "static" / "test_tomato.png"


class SettingsRead(BaseModel):
    ai_provider: str
    dify_api_key: str
    dify_base_url: str
    openai_api_key: str
    anthropic_api_key: str
    gemini_api_key: str
    gemini_model: str
    max_concurrent: int
    tal_api_key: str
    tal_model: str
    tal_reasoning_effort: str
    ai_prompt_round_1: str
    ai_prompt_round_2: str
    ai_prompt_round_3: str


class SettingsUpdate(BaseModel):
    ai_provider: Optional[str] = None
    dify_api_key: Optional[str] = None
    dify_base_url: Optional[str] = None
    openai_api_key: Optional[str] = None
    anthropic_api_key: Optional[str] = None
    gemini_api_key: Optional[str] = None
    gemini_model: Optional[str] = None
    max_concurrent: Optional[int] = None
    tal_api_key: Optional[str] = None
    tal_model: Optional[str] = None
    tal_reasoning_effort: Optional[str] = None
    ai_prompt_round_1: Optional[str] = None
    ai_prompt_round_2: Optional[str] = None
    ai_prompt_round_3: Optional[str] = None


@router.get("/", response_model=SettingsRead)
async def get_settings():
    return settings.to_dict()


@router.patch("/", response_model=SettingsRead)
async def update_settings(payload: SettingsUpdate):
    patch = {k: v for k, v in payload.model_dump().items() if v is not None}
    if patch:
        settings.update(patch)
    return settings.to_dict()


@router.post("/test-text")
async def test_text():
    """Test 1: Text echo — ask AI to repeat a phrase."""
    import time
    from app.services.ai import get_ai_adapter
    try:
        adapter = get_ai_adapter()
        t0 = time.time()
        result = await adapter.proofread(
            stem_latex="请复述以下文字：苹果是一种水果。",
            answer="（测试用）",
            solution_latex="（测试用）",
            subject="测试",
            round="测试",
        )
        latency = int((time.time() - t0) * 1000)
        has_keyword = "苹果" in result.markdown_output
        return {
            "success": has_keyword,
            "response": result.markdown_output[:300],
            "latency_ms": latency,
            "conclusion": result.conclusion,
        }
    except Exception as e:
        return {"success": False, "response": str(e), "latency_ms": 0}


@router.post("/test-image")
async def test_image():
    """Test 2: Image recognition — ask AI what's in the tomato image."""
    import time
    from app.services.ai import get_ai_adapter
    try:
        if not TOMATO_IMG.exists():
            return {"success": False, "response": "测试图片不存在", "latency_ms": 0}

        adapter = get_ai_adapter()
        t0 = time.time()
        result = await adapter.proofread(
            stem_latex="请观察配图并回答：图里是什么？请用中文简短回答。",
            answer=None,
            solution_latex=None,
            subject="测试",
            round="测试",
            image_paths=[str(TOMATO_IMG)],
        )
        latency = int((time.time() - t0) * 1000)
        response_lower = result.markdown_output.lower()
        has_keyword = any(k in response_lower for k in ["番茄", "西红柿", "tomato", "蕃茄"])
        return {
            "success": has_keyword,
            "response": result.markdown_output[:300],
            "latency_ms": latency,
        }
    except Exception as e:
        return {"success": False, "response": str(e), "latency_ms": 0}
