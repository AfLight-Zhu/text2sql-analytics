"""OpenAI 兼容 LLM 测试：mock HTTP，全程离线。"""

from __future__ import annotations

import json
import urllib.error
from typing import Any

import pytest

from text2sql.config import Settings
from text2sql.errors import ConfigError, SQLGenerationError
from text2sql.llm import MockLLM, OpenAICompatLLM, build_llm
from text2sql.llm.openai_compat import strip_code_fence
from text2sql.models import ColumnSchema, GenerationRequest


class _FakeResp:
    def __init__(self, payload: dict[str, Any]) -> None:
        self._data = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._data

    def __enter__(self) -> "_FakeResp":
        return self

    def __exit__(self, *exc: object) -> None:
        return None


def _chat_payload(content: str) -> dict[str, Any]:
    return {"choices": [{"message": {"role": "assistant", "content": content}}]}


def _request() -> GenerationRequest:
    return GenerationRequest(
        question="实付销售额",
        selected_columns=[ColumnSchema(table="dwd_orders", name="paid_amount", description="实付金额")],
        schema_context="dwd_orders.paid_amount：实付金额（别名：实付）",
        metric_context="销售额(实付口径): SUM(paid_amount)",
    )


def test_strip_code_fence_variants() -> None:
    assert strip_code_fence("```sql\nSELECT 1;\n```") == "SELECT 1;"
    assert strip_code_fence("SELECT 1;") == "SELECT 1;"
    assert strip_code_fence("  ```\nSELECT 2\n```  ") == "SELECT 2"


def test_generate_sql_calls_gateway_and_strips_fence(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}

    def fake_urlopen(req: Any, timeout: float = 0) -> _FakeResp:
        captured["url"] = req.full_url
        captured["auth"] = req.get_header("Authorization")
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return _FakeResp(_chat_payload("```sql\nSELECT SUM(paid_amount) FROM dwd_orders;\n```"))

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    llm = OpenAICompatLLM(model="deepseek-chat", api_key="sk-test", base_url="https://api.deepseek.com/")
    sql = llm.generate_sql(_request())

    assert sql == "SELECT SUM(paid_amount) FROM dwd_orders;"
    assert captured["url"] == "https://api.deepseek.com/chat/completions"
    assert captured["auth"] == "Bearer sk-test"
    body = captured["body"]
    assert body["model"] == "deepseek-chat"
    assert body["temperature"] == 0.0
    user_prompt = body["messages"][1]["content"]
    assert "SUM(paid_amount)" in user_prompt  # 语义层指标口径已注入
    assert "dwd_orders.paid_amount" in user_prompt


def test_explain_returns_model_text(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda req, timeout=0: _FakeResp(_chat_payload("实付销售额合计 457.0。")),
    )
    llm = OpenAICompatLLM(model="deepseek-chat", api_key="sk-test")
    text = llm.explain("实付销售额", "SELECT 1", ["paid_amount"], [(457.0,)])
    assert text == "实付销售额合计 457.0。"


def test_explain_falls_back_when_gateway_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(req: Any, timeout: float = 0) -> Any:
        raise urllib.error.URLError("offline")

    monkeypatch.setattr("urllib.request.urlopen", boom)
    llm = OpenAICompatLLM(model="deepseek-chat", api_key="sk-test")
    text = llm.explain("q", "SELECT 1", ["c"], [(1,), (2,)])
    assert "2 行" in text


def test_gateway_error_raises_typed_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(req: Any, timeout: float = 0) -> Any:
        raise urllib.error.URLError("connection refused")

    monkeypatch.setattr("urllib.request.urlopen", boom)
    llm = OpenAICompatLLM(model="deepseek-chat", api_key="sk-test")
    with pytest.raises(SQLGenerationError):
        llm.generate_sql(_request())


def test_invalid_response_raises_typed_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda req, timeout=0: _FakeResp({"unexpected": True}),
    )
    llm = OpenAICompatLLM(model="deepseek-chat", api_key="sk-test")
    with pytest.raises(SQLGenerationError):
        llm.generate_sql(_request())


def test_empty_key_and_model_rejected() -> None:
    with pytest.raises(SQLGenerationError):
        OpenAICompatLLM(model="deepseek-chat", api_key="")
    with pytest.raises(SQLGenerationError):
        OpenAICompatLLM(model=" ", api_key="sk-test")


def test_build_llm_selects_implementation() -> None:
    assert isinstance(build_llm(Settings(llm_provider="mock")), MockLLM)
    llm = build_llm(
        Settings(
            llm_provider="openai",
            llm_model="deepseek-chat",
            llm_base_url="https://api.deepseek.com",
            llm_api_key="sk-test",
        )
    )
    assert isinstance(llm, OpenAICompatLLM)
    assert llm.model == "deepseek-chat"
    with pytest.raises(ConfigError):
        build_llm(Settings(llm_provider="openai", llm_model="deepseek-chat"))
