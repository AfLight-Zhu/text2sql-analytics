"""SQL 安全校验测试：只读、危险语句、堆叠注入、越权、注释绕过。"""

import pytest

from text2sql.errors import PermissionDeniedError, UnsafeSQLError


def test_accept_readonly_select(validator):
    assert validator.validate("SELECT order_id FROM dwd_orders;") == "SELECT order_id FROM dwd_orders"


def test_reject_drop(validator):
    with pytest.raises(UnsafeSQLError):
        validator.validate("DROP TABLE dwd_orders")


def test_reject_delete_with_where(validator):
    with pytest.raises(UnsafeSQLError):
        validator.validate("DELETE FROM dwd_orders WHERE status = 1")


def test_reject_stacked_statements(validator):
    with pytest.raises(UnsafeSQLError, match="多条语句"):
        validator.validate("SELECT 1 FROM dwd_orders; DROP TABLE dim_product")


def test_reject_unknown_table(validator):
    with pytest.raises(UnsafeSQLError, match="未知数据表"):
        validator.validate("SELECT * FROM secret_table")


def test_reject_system_table(validator):
    with pytest.raises(UnsafeSQLError, match="系统表"):
        validator.validate("SELECT * FROM sqlite_master")


def test_role_permission_denied(validator):
    with pytest.raises(PermissionDeniedError):
        validator.validate("SELECT * FROM dws_sales_daily", user_role="intern")


def test_string_literal_does_not_false_positive(validator):
    # 'delete' 出现在字符串字面量中，不应误判为危险语句
    assert "delete" in validator.validate("SELECT 'delete' AS note FROM dwd_orders")


def test_comment_based_injection_rejected(validator):
    with pytest.raises(UnsafeSQLError):
        validator.validate("SELECT 1 /* harmless */ ; DROP TABLE dwd_orders")
