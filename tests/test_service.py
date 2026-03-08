"""端到端编排测试 + API 错误映射（LLM 用 MockLLM，全程离线）。"""

from text2sql.api import Text2SQLAPI
from text2sql.models import QueryRequest


def test_end_to_end_paid_sales(service):
    result = service.ask(QueryRequest(question="查询实付销售额"))
    assert result.sql.startswith("SELECT")
    assert "paid_amount" in result.sql
    assert result.metrics_resolved.get("销售额") == "实付口径"
    assert result.row_count == 1
    assert "示例数据" in result.explanation


def test_end_to_end_enum_filter(service):
    result = service.ask(QueryRequest(question="统计已支付订单数"))
    assert "status = 2" in result.sql
    assert result.row_count == 1
    assert result.rows[0][0] == 3


def test_end_to_end_group_by_product(service):
    result = service.ask(QueryRequest(question="各商品的订单数"))
    assert "GROUP BY" in result.sql
    assert "product_name" in result.columns
    assert result.row_count >= 1


def test_result_includes_selected_columns(service):
    result = service.ask(QueryRequest(question="已支付订单的销售额"))
    assert result.selected_columns
    assert all("." in name for name in result.selected_columns)


def test_api_success(service):
    resp = Text2SQLAPI(service).ask({"question": "查询实付销售额"})
    assert resp["ok"] is True
    assert resp["data"]["row_count"] == 1


def test_api_validation_error(service):
    resp = Text2SQLAPI(service).ask({"question": ""})
    assert resp["ok"] is False
    assert resp["code"] == "E_REQUEST"


def test_api_permission_error(service):
    # "各商品的订单数" 会 JOIN dim_product，intern 角色无权访问该表
    resp = Text2SQLAPI(service).ask(
        {"question": "各商品的订单数", "user_role": "intern"}
    )
    assert resp["ok"] is False
    assert resp["code"] == "E_PERMISSION"
