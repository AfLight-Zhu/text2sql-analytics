"""Schema Linking：从数百字段中筛出与问题相关的少量字段。

设计重点——为什么不能把全部字段塞进 prompt：
  * 600+ 字段全量注入会占用大量 token，噪声高，LLM 更容易选错字段；
  * 本模块用「问题分词 -> 多源打分 -> Top-K 截断」把候选压到十几个字段。

打分信号（可解释、可调权重）：
  * 字段名命中（英文 token / 中文子串）权重最高；
  * 语义层别名命中（如"下单时间" -> created_at）；
  * 字段业务含义命中；
  * 表名命中（问题里直接点名某张表时，该表字段整体加权）；
  * 枚举值中文含义命中（如"已支付"）。

分词：中文取 2-gram（无需第三方分词器），英文/数字按正则切词，离线可跑。
"""

from __future__ import annotations

import re

from text2sql.errors import SchemaLinkError
from text2sql.models import ColumnSchema
from text2sql.semantic.layer import SemanticLayer

_WORD_RE = re.compile(r"[a-zA-Z0-9_]+")


def tokenize(text: str) -> set[str]:
    """把文本切成 token 集合：英文/数字整词 + 中文 2-gram。"""
    text = text.lower()
    tokens: set[str] = set(_WORD_RE.findall(text))
    chinese = "".join(re.findall(r"[\u4e00-\u9fff]", text))
    for i in range(len(chinese) - 1):
        tokens.add(chinese[i : i + 2])
    if len(chinese) == 1:
        tokens.add(chinese)
    return tokens


class SchemaLinker:
    """基于打分的相关字段筛选器。"""

    def __init__(
        self,
        columns: list[ColumnSchema],
        semantic: SemanticLayer | None = None,
        top_k: int = 12,
        min_score: float = 0.0,
    ) -> None:
        if top_k < 1:
            raise ValueError("top_k 必须 >= 1")
        self.columns = list(columns)
        self.semantic = semantic
        self.top_k = top_k
        self.min_score = min_score

    def score_column(self, col: ColumnSchema, q_tokens: set[str], mentioned_tables: set[str]) -> float:
        """计算单个字段的相关分，分值越高越相关。"""
        score = 0.0
        name_tokens = tokenize(col.name)
        if name_tokens & q_tokens:
            score += 3.0

        alias_tokens: set[str] = set()
        for alias in col.aliases:
            alias_tokens |= tokenize(alias)
        if alias_tokens & q_tokens:
            score += 2.5

        if tokenize(col.description) & q_tokens:
            score += 1.5

        enum_text = " ".join(col.enum_values.values())
        if tokenize(enum_text) & q_tokens:
            score += 2.0

        if col.table.lower() in mentioned_tables:
            score += 1.0
        return score

    def link(self, question: str) -> list[ColumnSchema]:
        """返回与问题最相关的至多 top_k 个字段（按分数降序，稳定排序）。"""
        q_tokens = tokenize(question)
        if not q_tokens:
            raise SchemaLinkError("问题分词结果为空，无法进行 Schema Linking")

        lowered_question = question.lower()
        mentioned_tables = {
            col.table.lower() for col in self.columns if col.table.lower() in lowered_question
        }

        scored: list[tuple[float, int, ColumnSchema]] = []
        for idx, col in enumerate(self.columns):
            s = self.score_column(col, q_tokens, mentioned_tables)
            if s >= self.min_score and s > 0:
                scored.append((s, idx, col))

        if not scored:
            raise SchemaLinkError(f"未找到与问题相关的字段：{question}")

        # -idx 保证同分时按原始目录顺序（稳定、可复现）
        scored.sort(key=lambda item: (-item[0], item[1]))
        return [col for _, _, col in scored[: self.top_k]]
