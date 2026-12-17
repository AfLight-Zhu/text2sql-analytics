"""OpenAI 兼容 Chat Completions 客户端（真实 LLM 接入，仅依赖标准库 urllib）。

可接 DeepSeek / OpenAI / 任意兼容网关：只需在 ``.env`` 或环境变量设置
``T2SQL_LLM_PROVIDER=openai``、``T2SQL_LLM_BASE_URL``、``T2SQL_LLM_MODEL``、
``T2SQL_LLM_API_KEY``。密钥只从配置读取，禁止写死在代码里。

设计要点：
  * 与 ``MockLLM`` 实现同一个 :class:`text2sql.llm.base.LLM` 协议，业务层零改动；
  * ``generate_sql`` 只信任语义层注入的上下文，要求模型只输出 SQL，并剥离 Markdown 代码围栏；
  * 生成结果仍要经过 ``SQLValidator`` 安全校验，模型输出永远不被直接执行。
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request

from text2sql.errors import SQLGenerationError
from text2sql.models import GenerationRequest

_FENCE_RE = re.compile(r"^```(?:sql|sqlite)?\s*|\s*```$", flags=re.IGNORECASE)


def strip_code_fence(text: str) -> str:
    """去掉模型常见的 Markdown 代码围栏，返回纯 SQL 文本。"""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = _FENCE_RE.sub("", cleaned).strip()
    return cleaned


class OpenAICompatLLM:
    """调用 ``{base_url}/chat/completions`` 的真实 LLM 实现。"""

    def __init__(
        self,
        *,
        model: str,
        api_key: str,
        base_url: str = "https://api.deepseek.com",
        temperature: float = 0.0,
        timeout_s: float = 60.0,
    ) -> None:
        if not api_key or not api_key.strip():
            raise SQLGenerationError("OpenAICompatLLM 需要非空 api_key")
        if not model or not model.strip():
            raise SQLGenerationError("OpenAICompatLLM 需要非空 model")
        self.model = model.strip()
        self._api_key = api_key.strip()
        self._base_url = (base_url or "https://api.deepseek.com").rstrip("/")
        self.temperature = temperature
        self.timeout_s = timeout_s

    # ------------------------------------------------------------------ HTTP
    def _chat(self, messages: list[dict[str, str]], *, max_tokens: int = 512) -> str:
        payload = json.dumps(
            {
                "model": self.model,
                "messages": messages,
                "temperature": self.temperature,
                "max_tokens": max_tokens,
            },
            ensure_ascii=False,
        ).encode("utf-8")
        req = urllib.request.Request(
            f"{self._base_url}/chat/completions",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self._api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            content = body["choices"][0]["message"]["content"]
            if not isinstance(content, str):
                raise TypeError("message.content 非字符串")
            return content.strip()
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise SQLGenerationError(f"LLM 网关请求失败: {exc}") from exc
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise SQLGenerationError(f"LLM 网关响应格式非法: {exc}") from exc

    # ------------------------------------------------------------ LLM 协议
    def generate_sql(self, request: GenerationRequest) -> str:
        """根据问题 + 语义层上下文生成一条 SQLite 只读查询。"""
        columns_desc = "\n".join(
            f"- {col.qualified_name} ({col.data_type})：{col.description or '无说明'}"
            for col in request.selected_columns
        )
        system = (
            "你是企业数据仓库的 SQL 生成助手，目标数据库是 SQLite。\n"
            "规则：\n"
            "1. 只输出一条只读 SELECT 语句，不要解释、不要 Markdown 代码块；\n"
            "2. 只能使用下面给出的表和字段，禁止编造字段；\n"
            "3. 指标口径与枚举值必须严格使用语义层给出的定义，不要自行猜测中文状态；\n"
            "4. 不要生成 INSERT/UPDATE/DELETE/DROP/PRAGMA/ATTACH 等写操作或多语句。"
        )
        user = (
            f"【语义层字段与别名】\n{request.schema_context or columns_desc}\n\n"
            f"【选中字段】\n{columns_desc}\n\n"
            f"【指标口径】\n{request.metric_context or '（无）'}\n\n"
            f"【用户问题】\n{request.question}\n\n"
            "请输出 SQL："
        )
        text = self._chat(
            [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            max_tokens=512,
        )
        sql = strip_code_fence(text)
        if not sql:
            raise SQLGenerationError("LLM 返回了空 SQL")
        return sql

    def explain(self, question: str, sql: str, columns: list[str], rows: list[tuple]) -> str:
        """基于查询结果生成简明中文解释。"""
        preview = "\n".join(
            " | ".join(str(cell) for cell in row) for row in rows[:10]
        ) or "（空结果集）"
        system = "你是数据分析助手，用一到两句简洁中文解释查询结果，不要编造未出现的数据。"
        user = (
            f"问题：{question}\n执行 SQL：{sql}\n"
            f"列：{', '.join(columns) or '无'}\n结果（最多前 10 行，共 {len(rows)} 行）：\n{preview}"
        )
        try:
            return self._chat(
                [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                max_tokens=256,
            )
        except SQLGenerationError:
            # 解释失败不影响已执行出的查询结果
            return f"查询完成，共 {len(rows)} 行（结果解释生成失败，已保留原始表格）。"
