"""LLM 接口抽象。

借鉴 LangChain SQL agent 的「模型与业务解耦」思路，但用标准库 typing.Protocol
定义最小接口，避免引入重量级依赖；真实接入时实现同一协议即可（见 mock.py 注释）。
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from text2sql.models import GenerationRequest


@runtime_checkable
class LLM(Protocol):
    """文本生成接口：把结构化请求转换为 SQL 与结果解释。"""

    def generate_sql(self, request: GenerationRequest) -> str:
        """根据问题 + 注入的语义上下文生成一条只读 SQL。"""
        ...

    def explain(self, question: str, sql: str, columns: list[str], rows: list[tuple]) -> str:
        """根据查询结果生成自然语言解释。"""
        ...
