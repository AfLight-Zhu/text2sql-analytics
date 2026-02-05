"""语义层：把散落在多个系统的字段含义、别名、枚举、指标口径沉淀为可注入的上下文。

解决的问诊歧义（设计重点）：
  1) 同一指标多口径 —— 例如"销售额"可指下单金额(GMV)或实付金额，
     通过 MetricDefinition.variants + 触发词做显式消歧，并标记歧义。
  2) 字段别名 —— 业务方说"下单时间/创建时间"，物理字段是 created_at，
     通过别名归一（resolve_column）把口语映射回标准字段。
  3) 枚举值 —— "已支付"对应 status=2，避免 LLM 猜测中文枚举的字符串写法。
"""

from __future__ import annotations

from text2sql.errors import SemanticLayerError
from text2sql.models import ColumnSchema, MetricDefinition


class SemanticLayer:
    """语义层注册表，负责字段归一、指标消歧与上下文渲染。"""

    def __init__(
        self,
        columns: list[ColumnSchema],
        metrics: list[MetricDefinition] | None = None,
    ) -> None:
        self.columns = list(columns)
        self.metrics = list(metrics or [])
        self._column_index = {c.qualified_name: c for c in self.columns}
        self._metric_index = {m.name: m for m in self.metrics}
        self._alias_map: dict[str, str] = {}
        self._build_alias_index()

    def _build_alias_index(self) -> None:
        """建立 别名/中文叫法 -> 标准字段全名 的倒排索引。"""
        for col in self.columns:
            candidates = {col.name.lower(), col.description}
            candidates.update(a.lower() for a in col.aliases)
            for alias in candidates:
                alias = alias.strip()
                if not alias:
                    continue
                existing = self._alias_map.get(alias)
                if existing and existing != col.qualified_name:
                    # 一个别名命中多字段：保留首个并跳过，避免错误归一；歧义交由上层提示。
                    continue
                self._alias_map[alias] = col.qualified_name

    def resolve_column(self, term: str) -> str | None:
        """把一个别名/口语词归一为字段全名（table.name），找不到返回 None。"""
        return self._alias_map.get(term.strip().lower())

    def resolve_metric(self, question: str) -> dict[str, tuple[str, str, bool]]:
        """解析问题涉及的指标口径。

        返回 {指标名: (口径名, sql 片段, 是否歧义)}。仅当问题文本命中
        指标标准名或某个别名时才认为涉及该指标。
        """
        resolved: dict[str, tuple[str, str, bool]] = {}
        for metric in self.metrics:
            triggers = {metric.name.lower(), *(a.lower() for a in metric.aliases)}
            if not any(t in question.lower() for t in triggers):
                continue
            variant_name, variant, ambiguous = metric.resolve(question)
            resolved[metric.name] = (variant_name, variant.sql_template, ambiguous)
        return resolved

    def inject_context(self, selected: list[ColumnSchema], question: str) -> tuple[str, str]:
        """生成注入 LLM prompt 的两段上下文：schema 上下文 + 指标口径上下文。

        该方法是语义层的核心价值：把"原始字段清单"变成"带业务含义的可读说明"，
        让 LLM 无需靠字段名猜测枚举值和别名。
        """
        if not selected:
            raise SemanticLayerError("没有可注入语义上下文的字段")

        lines = ["可用字段（表名.字段名 / 类型 / 业务含义 / 别名 / 枚举）："]
        for col in selected:
            parts = [f"- {col.qualified_name} ({col.data_type})"]
            if col.description:
                parts.append(f"含义={col.description}")
            if col.aliases:
                parts.append(f"别名={'、'.join(col.aliases)}")
            if col.enum_values:
                enum_desc = "，".join(f"{k}={v}" for k, v in col.enum_values.items())
                parts.append(f"枚举={enum_desc}")
            lines.append("；".join(parts) + "。")

        metric_lines: list[str] = []
        for name, (variant, sql_tpl, ambiguous) in self.resolve_metric(question).items():
            note = "【检测到多口径歧义，优先使用触发词命中的口径】" if ambiguous else ""
            metric_lines.append(f"- 指标 {name}：选用口径={variant}，SQL 片段={sql_tpl}{note}")
        if not metric_lines:
            metric_lines.append("- 本问题未命中预定义指标，请基于上述字段含义自行聚合。")

        return "\n".join(lines), "\n".join(metric_lines)

    def get_column(self, qualified_name: str) -> ColumnSchema | None:
        return self._column_index.get(qualified_name)
