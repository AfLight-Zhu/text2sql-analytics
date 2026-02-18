"""LLM 子包：用 Protocol 抽象模型调用，便于 mock 与替换真实实现。"""

from text2sql.llm.base import LLM
from text2sql.llm.mock import MockLLM

__all__ = ["LLM", "MockLLM"]
