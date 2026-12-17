"""LLM 子包：用 Protocol 抽象模型调用，mock 与真实 OpenAI 兼容实现可互换。"""

from text2sql.config import Settings
from text2sql.llm.base import LLM
from text2sql.llm.mock import MockLLM
from text2sql.llm.openai_compat import OpenAICompatLLM


def build_llm(settings: Settings) -> LLM:
    """按配置构造 LLM：mock（离线）或 openai（OpenAI 兼容网关，如 DeepSeek）。"""
    provider = (settings.llm_provider or "mock").strip().lower()
    if provider == "mock":
        return MockLLM()
    if provider == "openai":
        settings.require_real_llm_ready()
        return OpenAICompatLLM(
            model=settings.llm_model,
            api_key=settings.llm_api_key,
            base_url=settings.llm_base_url or "https://api.deepseek.com",
            temperature=settings.llm_temperature,
        )
    raise ValueError(f"不支持的 LLM provider: {settings.llm_provider}")


__all__ = ["LLM", "MockLLM", "OpenAICompatLLM", "build_llm"]
