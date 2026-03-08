"""语义层测试：别名归一、指标多口径消歧、上下文注入。"""



def test_alias_resolution(semantic):
    assert semantic.resolve_column("下单时间") == "dwd_orders.created_at"
    assert semantic.resolve_column("实付金额").startswith("dwd_orders")


def test_unknown_alias_returns_none(semantic):
    assert semantic.resolve_column("不存在的字段") is None


def test_metric_default_variant(semantic):
    resolved = semantic.resolve_metric("查询订单数")
    # 未命中指标别名时不强行解析指标（订单数非定义指标）
    assert resolved == {}


def test_metric_disambiguation_by_trigger(semantic):
    resolved = semantic.resolve_metric("查询实付销售额")
    assert "销售额" in resolved
    variant, sql, ambiguous = resolved["销售额"]
    assert variant == "实付口径"
    assert "paid_amount" in sql
    assert ambiguous is False


def test_metric_default_when_no_trigger(semantic):
    resolved = semantic.resolve_metric("总销售额是多少")
    variant, sql, ambiguous = resolved["销售额"]
    assert variant == "default"
    assert "order_amount" in sql
    assert ambiguous is False


def test_inject_context_contains_enum_and_alias(semantic, linker):
    selected = linker.link("已支付订单的销售额")
    schema_ctx, metric_ctx = semantic.inject_context(selected, "已支付订单的实付销售额")
    assert "已支付" in schema_ctx and "status" in schema_ctx
    assert "实付金额" in schema_ctx
    assert "实付口径" in metric_ctx and "paid_amount" in metric_ctx
