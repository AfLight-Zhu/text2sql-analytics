"""Schema Linking 测试：分词、打分、Top-K 截断、无匹配报错。"""

from text2sql.errors import SchemaLinkError
from text2sql.schema.linker import SchemaLinker, tokenize


def test_tokenize_chinese_and_english():
    tokens = tokenize("查询GMV订单的 paid_amount")
    assert "gmv" in tokens
    assert "paid_amount" in tokens
    assert "订单" in tokens


def test_link_selects_relevant_columns(linker):
    selected = linker.link("各商品的订单数")
    names = {c.qualified_name for c in selected}
    assert "dim_product.product_name" in names


def test_link_respects_top_k():
    small = SchemaLinker(
        __import__("text2sql.demo", fromlist=["DEMO_COLUMNS"]).DEMO_COLUMNS,
        top_k=3,
    )
    assert len(small.link("订单金额 商品 类目 品牌 状态 日期")) <= 3


def test_link_no_match_raises(linker):
    try:
        linker.link("!!! ??? 123456789")
    except SchemaLinkError as exc:
        assert exc.code == "E_SCHEMA_LINK"
    else:
        raise AssertionError("应当抛出 SchemaLinkError")


def test_link_is_deterministic(linker):
    a = [c.qualified_name for c in linker.link("已支付订单的销售额")]
    b = [c.qualified_name for c in linker.link("已支付订单的销售额")]
    assert a == b
