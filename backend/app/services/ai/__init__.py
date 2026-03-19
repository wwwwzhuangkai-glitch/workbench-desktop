from app.services.ai.base import AIAdapter, AIResult
from app.config import settings


def get_ai_adapter() -> AIAdapter:
    provider = settings.AI_PROVIDER.lower()
    if provider == "dify":
        from app.services.ai.dify import DifyAdapter
        return DifyAdapter()
    elif provider in ("openai", "claude", "direct"):
        from app.services.ai.direct import DirectLLMAdapter
        return DirectLLMAdapter()
    elif provider == "gemini":
        from app.services.ai.gemini import GeminiAdapter
        return GeminiAdapter()
    elif provider == "tal":
        from app.services.ai.tal import TalAdapter
        return TalAdapter()
    # Fallback: use Gemini as default
    from app.services.ai.gemini import GeminiAdapter
    return GeminiAdapter()


__all__ = ["AIAdapter", "AIResult", "get_ai_adapter"]
