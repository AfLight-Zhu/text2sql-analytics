"""确定性 Mock LLM：完全离线、可复现，用于演示与测试。

它不调用任何网络/API，而是根据问题关键词套用 SQL 模板，模拟「语义层注入后
LLM 生成 SQL」的行为。真实项目里把此类替换为 OpenAI/Etcd 兼容实现即可，
只需实现 llm.base.LLM 协议：

    class OpenAILLM:
        def generate_sql(self, request):
            prompt = render(request.schema_context, request.metric_context, request.question)
            return strip_code_fence(client.chat(prompt))

注意：mock 的模板只使用演示语义层中确实存在的字段与枚举值，
保证生成结果能通过后续的真实 SQLite 执行。
"""

from __future__ import annotations

from text2sql.errors import SQLGenerationError
from text2sql.models import GenerationRequest

# 状态中文叫法 -> 物理枚举值（与 demo.py 的语义层一致）
_STATUS_MAP: dict[str, int] = {
    "已支付": 2,
    "待支付": 1,
    "已取消": 3,
    "已退款": 4,
    "退款": 4,
}


class MockLLM:
    """离线规则式 LLM，模拟 Text-to-SQL 生成与结果解释。"""

    def generate_sql(self, request: GenerationRequest) -> str:
        question = request.question
        q = question.lower()

        # 1) 指标口径：优先使用语义层解析出的 SQL 片段（体现注入生效）。
        aggregate: str | None = None
        if "销售额" in question or "gmv" in q or "成交额" in question or "实付" in question:
            if "实付" in question:
                aggregate = "SUM(paid_amount)"
            elif request.metric_context and "SUM(paid_amount)" in request.metric_context:
                aggregate = "SUM(paid_amount)"
            else:
                aggregate = "SUM(order_amount)"
        elif "订单数" in question or "订单量" in question or "多少单" in question:
            aggregate = "COUNT(*)"

        # 2) 维度分组：按商品 / 按天。
        group_select = ""
        group_by = ""
        order_by = ""
        if "各商品" in question or "按商品" in question or "每个商品" in question:
            group_select = "p.product_name AS product_name, "
            group_by = " GROUP BY p.product_name"
            order_by = " ORDER BY 1"
        elif "按天" in question or "每天" in question or "日" in question and "日期" in question:
            group_select = "order_date, "
            group_by = " GROUP BY order_date"
            order_by = " ORDER BY order_date"

        # 3) 过滤条件：状态枚举（用语义层枚举值，而非猜测中文字符串）。
        where = ""
        for word, code in _STATUS_MAP.items():
            if word in question:
                where = f" WHERE o.status = {code}"
                break

        # 4) 聚合 / 明细。
        if aggregate:
            select_clause = f"SELECT {group_select}{aggregate} AS metric_value"
            from_clause = " FROM dwd_orders o"
            if group_select:
                from_clause += " JOIN dim_product p ON o.product_id = p.product_id"
        else:
            select_clause = f"SELECT {group_select}o.order_id, o.order_amount, o.paid_amount, o.status"
            from_clause = " FROM dwd_orders o"
            if group_select:
                from_clause += " JOIN dim_product p ON o.product_id = p.product_id"

        sql = f"{select_clause}{from_clause}{where}{group_by}{order_by};"
        if "SELECT" not in sql.upper():
            raise SQLGenerationError("mock LLM 未能构造 SQL")
        return sql

    def explain(self, question: str, sql: str, columns: list[str], rows: list[tuple]) -> str:
        if not rows:
            return "查询成功，但没有匹配的数据。"
        first = rows[0]
        if len(columns) == 1 and len(rows) == 1:
            return f"查询完成：结果为 {first[0]}（共 1 行）。（示例数据，仅供参考）"
        preview = "；".join(f"{columns[i]}={row[i]}" for i in range(min(len(columns), 2)) for row in [first])
        return f"查询完成，共 {len(rows)} 行。首行示例：{preview}。（示例数据，仅供参考）"
