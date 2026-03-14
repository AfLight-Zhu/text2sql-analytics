"""示例2：语义层消歧 + SQL 安全校验演示（离线）。

展示两个典型歧义场景：
  * "销售额" 在 "实付"/默认 两种口径下的消歧；
  * 危险 SQL / 越权访问如何被拦截。

运行： python examples/semantic_disambiguation.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from text2sql.demo import DEMO_ROLE_PERMISSIONS, build_demo_semantic_layer  # noqa: E402
from text2sql.errors import Text2SQLError
from text2sql.sql.validator import SQLValidator

validator = SQLValidator(known_tables={"dwd_orders", "dim_product", "dws_sales_daily"},
                         role_permissions=DEMO_ROLE_PERMISSIONS)


def main() -> None:
    semantic = build_demo_semantic_layer()
    print("【指标口径消歧】")
    for question in ["总销售额", "实付销售额"]:
        resolved = semantic.resolve_metric(question)
        print(f"  问：{question} -> {resolved}")

    print("\n【字段别名归一】")
    for term in ["下单时间", "实付金额", "订单状态"]:
        print(f"  {term} -> {semantic.resolve_column(term)}")

    print("\n【SQL 安全校验】")
    cases = [
        ("SELECT order_id FROM dwd_orders", "analyst"),
        ("DELETE FROM dwd_orders WHERE status=1", "analyst"),
        ("SELECT * FROM dwd_orders; DROP TABLE dim_product", "analyst"),
        ("SELECT * FROM dws_sales_daily", "intern"),
    ]
    for sql, role in cases:
        try:
            validator.validate(sql, user_role=role)
            print(f"  ✅ 放行 [{role}] {sql}")
        except Text2SQLError as exc:
            print(f"  🚫 拦截 [{role}] {sql} -> {exc}")


if __name__ == "__main__":
    main()
