"""Controller/API 层：解析请求、统一错误映射，不含业务逻辑。

真实项目可在此挂 FastAPI；这里用纯函数保持离线可测、零额外依赖。
"""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from text2sql.errors import Text2SQLError
from text2sql.service import Text2SQLService


class Text2SQLAPI:
    """薄封装：dict 请求 -> dict 响应，便于被 Web 框架或脚本调用。"""

    def __init__(self, service: Text2SQLService) -> None:
        self.service = service

    def ask(self, payload: dict[str, Any]) -> dict[str, Any]:
        """处理一次问数请求；失败时返回结构化错误而非抛出。"""
        try:
            from text2sql.models import QueryRequest

            request = QueryRequest(**payload)
            result = self.service.ask(request)
            return {"ok": True, "data": result.model_dump()}
        except ValidationError as exc:
            return {"ok": False, "code": "E_REQUEST", "error": str(exc)}
        except Text2SQLError as exc:
            return {"ok": False, "code": exc.code, "error": exc.message}
