"""业务编排层：把问数全链路串起来。

数据流：
    问题 -> Schema Linking 筛字段 -> 语义层注入 -> LLM 生成 SQL
         -> 安全校验 -> 只读执行 -> 结果解释 -> 可审计 QueryResult
"""

from __future__ import annotations

from text2sql.llm.base import LLM
from text2sql.models import GenerationRequest, QueryRequest, QueryResult
from text2sql.schema.linker import SchemaLinker
from text2sql.semantic.layer import SemanticLayer
from text2sql.sql.executor import SQLExecutor
from text2sql.sql.validator import SQLValidator


class Text2SQLService:
    """Text-to-SQL 编排服务，所有外部依赖通过构造注入，便于测试。"""

    def __init__(
        self,
        semantic: SemanticLayer,
        linker: SchemaLinker,
        llm: LLM,
        validator: SQLValidator,
        executor: SQLExecutor,
    ) -> None:
        self.semantic = semantic
        self.linker = linker
        self.llm = llm
        self.validator = validator
        self.executor = executor

    def ask(self, request: QueryRequest) -> QueryResult:
        """把自然语言问题转换为可审计的查询结果。"""
        warnings: list[str] = []

        # 1) Schema Linking：从大目录筛出相关字段
        selected = self.linker.link(request.question)

        # 2) 语义层注入：字段含义/别名/枚举 + 指标口径消歧
        schema_ctx, metric_ctx = self.semantic.inject_context(selected, request.question)

        # 3) LLM 生成 SQL（真实实现在此渲染 prompt；测试用 MockLLM）
        gen_request = GenerationRequest(
            question=request.question,
            selected_columns=selected,
            schema_context=schema_ctx,
            metric_context=metric_ctx,
        )
        raw_sql = self.llm.generate_sql(gen_request)

        # 4) 安全校验：只读、危险语句、表权限
        safe_sql = self.validator.validate(raw_sql, user_role=request.user_role)

        # 5) 只读执行 + 行数上限
        columns, rows, truncated = self.executor.execute(safe_sql)
        if truncated:
            warnings.append(f"结果超过上限，已截断至 {self.executor.max_rows} 行")

        # 6) 指标口径与歧义提示
        metrics_resolved: dict[str, str] = {}
        for name, (variant, _sql, ambiguous) in self.semantic.resolve_metric(request.question).items():
            metrics_resolved[name] = variant
            if ambiguous:
                warnings.append(f"指标「{name}」检测到多口径，已按触发词选择：{variant}")

        # 7) 结果解释
        explanation = self.llm.explain(request.question, safe_sql, columns, rows)

        return QueryResult(
            question=request.question,
            sql=safe_sql,
            columns=columns,
            rows=rows,
            explanation=explanation,
            selected_columns=[c.qualified_name for c in selected],
            metrics_resolved=metrics_resolved,
            warnings=warnings,
            row_count=len(rows),
            truncated=truncated,
        )
