"""核心数据模型：字段 Schema、语义层定义、请求与结果，全部用 pydantic 校验边界。"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, field_validator


class ColumnSchema(BaseModel):
    """一个物理字段的元信息（演示库为精简版，真实项目可达数百字段）。"""

    table: str = Field(min_length=1, description="所属表名")
    name: str = Field(min_length=1, description="字段名")
    data_type: str = Field(default="TEXT", description="数据类型")
    description: str = Field(default="", description="业务含义")
    aliases: list[str] = Field(default_factory=list, description="常见别名/口语叫法")
    enum_values: dict[str, str] = Field(default_factory=dict, description="枚举值 -> 中文含义")

    @property
    def qualified_name(self) -> str:
        return f"{self.table}.{self.name}"


class MetricDefinition(BaseModel):
    """一个业务指标的定义，可含多个口径（同一指标多种算法）。"""

    name: str = Field(min_length=1, description="指标标准名")
    description: str = Field(default="", description="业务口径说明")
    aliases: list[str] = Field(default_factory=list, description="指标别名")
    # 口径：名称 -> {sql 片段, 触发词, 说明}。default 口径必须存在。
    variants: dict[str, "MetricVariant"] = Field(default_factory=dict)

    def resolve(self, question: str) -> tuple[str, "MetricVariant", bool]:
        """根据问题中的触发词选择口径；返回 (口径名, 定义, 是否存在歧义)。

        选择优先级：显式触发词命中 > default。命中多个触发词视为歧义，
        仍返回一个但标记 ambiguous=True，供上层在结果解释中提示用户。
        """
        if "default" not in self.variants:
            raise KeyError(f"指标 {self.name} 缺少 default 口径")
        hits = [
            fname
            for fname, variant in self.variants.items()
            if fname != "default" and any(kw in question for kw in variant.triggers)
        ]
        if len(hits) == 1:
            return hits[0], self.variants[hits[0]], False
        if len(hits) > 1:
            return hits[0], self.variants[hits[0]], True
        return "default", self.variants["default"], False


class MetricVariant(BaseModel):
    """指标的某一种计算口径。"""

    sql_template: str = Field(min_length=1, description="聚合 SQL 片段，如 SUM(paid_amount)")
    triggers: list[str] = Field(default_factory=list, description="命中该口径的关键词")
    description: str = Field(default="", description="口径说明")


MetricDefinition.model_rebuild()


class GenerationRequest(BaseModel):
    """交给 LLM 的结构化生成请求（真实实现据此渲染 prompt）。"""

    question: str = Field(min_length=1)
    selected_columns: list[ColumnSchema] = Field(default_factory=list)
    schema_context: str = Field(default="", description="注入的字段含义/别名/枚举上下文")
    metric_context: str = Field(default="", description="注入的指标口径消歧上下文")


class QueryRequest(BaseModel):
    """用户问数请求。"""

    question: str = Field(min_length=1, max_length=500, description="自然语言问题")
    user_role: str = Field(default="analyst", min_length=1, description="用户角色，用于权限校验")

    @field_validator("question")
    @classmethod
    def _strip_question(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("question 不能为空白")
        return value


class QueryResult(BaseModel):
    """一次问数的完整结果，可审计。"""

    question: str
    sql: str = Field(description="通过安全校验后实际执行的 SQL")
    columns: list[str] = Field(default_factory=list, description="结果列名")
    rows: list[tuple[Any, ...]] = Field(default_factory=list, description="结果行")
    explanation: str = Field(default="", description="自然语言结果解释")
    selected_columns: list[str] = Field(default_factory=list, description="Schema Linking 选中的字段")
    metrics_resolved: dict[str, str] = Field(default_factory=dict, description="指标 -> 选用口径")
    warnings: list[str] = Field(default_factory=list, description="歧义/截断等提示")
    row_count: int = Field(default=0, description="返回行数")
    truncated: bool = Field(default=False, description="结果是否被截断")
