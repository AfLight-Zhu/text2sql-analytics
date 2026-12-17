"""演示数据装配：用电商主题数仓的精简版，串起完整问数链路。

说明：真实项目梳理了约 600+ 字段；此处用 3 张表 / 20 余字段演示同一套机制，
规模缩小但语义层、Schema Linking、安全校验的设计完全一致。所有数据均为示例数据。
"""

from __future__ import annotations

from text2sql.llm import build_llm
from text2sql.llm.base import LLM
from text2sql.llm.mock import MockLLM
from text2sql.models import ColumnSchema, MetricDefinition, MetricVariant
from text2sql.schema.linker import SchemaLinker
from text2sql.semantic.layer import SemanticLayer
from text2sql.service import Text2SQLService
from text2sql.sql.executor import SQLExecutor
from text2sql.sql.validator import SQLValidator

# ---------------------------------------------------------------------------
# 1) 字段目录（演示精简版）
# ---------------------------------------------------------------------------
DEMO_COLUMNS: list[ColumnSchema] = [
    ColumnSchema(table="dwd_orders", name="order_id", data_type="INTEGER", description="订单唯一编号",
                 aliases=["订单号", "订单编号"]),
    ColumnSchema(table="dwd_orders", name="product_id", data_type="INTEGER", description="商品编号",
                 aliases=["商品ID", "商品编号"]),
    ColumnSchema(table="dwd_orders", name="customer_id", data_type="INTEGER", description="客户编号",
                 aliases=["用户ID", "客户编号"]),
    ColumnSchema(table="dwd_orders", name="order_amount", data_type="REAL", description="下单金额（GMV，未扣退款）",
                 aliases=["下单金额", "GMV", "订单金额"]),
    ColumnSchema(table="dwd_orders", name="paid_amount", data_type="REAL", description="实付金额（扣除优惠与退款）",
                 aliases=["实付金额", "支付金额"]),
    ColumnSchema(table="dwd_orders", name="status", data_type="INTEGER", description="订单状态",
                 aliases=["订单状态", "状态"],
                 enum_values={"1": "待支付", "2": "已支付", "3": "已取消", "4": "已退款"}),
    ColumnSchema(table="dwd_orders", name="order_date", data_type="TEXT", description="下单日期（YYYY-MM-DD）",
                 aliases=["下单日期", "日期", "统计日期"]),
    ColumnSchema(table="dwd_orders", name="created_at", data_type="TEXT", description="订单创建时间",
                 aliases=["下单时间", "创建时间"]),
    ColumnSchema(table="dim_product", name="product_id", data_type="INTEGER", description="商品编号",
                 aliases=["商品ID", "商品编号"]),
    ColumnSchema(table="dim_product", name="product_name", data_type="TEXT", description="商品名称",
                 aliases=["商品名", "产品名称"]),
    ColumnSchema(table="dim_product", name="category", data_type="TEXT", description="商品类目",
                 aliases=["类目", "品类"],
                 enum_values={"电子": "电子产品", "服饰": "服装服饰", "食品": "食品生鲜"}),
    ColumnSchema(table="dim_product", name="brand", data_type="TEXT", description="品牌名称",
                 aliases=["品牌"]),
    ColumnSchema(table="dws_sales_daily", name="order_date", data_type="TEXT", description="统计日期",
                 aliases=["日期", "统计日期"]),
    ColumnSchema(table="dws_sales_daily", name="gmv", data_type="REAL", description="当日下单金额",
                 aliases=["GMV", "成交额"]),
    ColumnSchema(table="dws_sales_daily", name="paid_gmv", data_type="REAL", description="当日实付金额",
                 aliases=["实付金额"]),
    ColumnSchema(table="dws_sales_daily", name="order_cnt", data_type="INTEGER", description="当日订单数",
                 aliases=["订单数", "单量"]),
]

# ---------------------------------------------------------------------------
# 2) 指标定义：同一指标多口径（消歧重点）
# ---------------------------------------------------------------------------
DEMO_METRICS: list[MetricDefinition] = [
    MetricDefinition(
        name="销售额",
        description="销售额有两种口径：GMV（下单金额）与实付金额，业务方常混用",
        aliases=["成交额", "GMV"],
        variants={
            "default": MetricVariant(
                sql_template="SUM(o.order_amount)",
                triggers=[],
                description="默认口径：下单金额 GMV",
            ),
            "实付口径": MetricVariant(
                sql_template="SUM(o.paid_amount)",
                triggers=["实付", "支付金额", "到账"],
                description="扣除优惠与退款后的实付金额",
            ),
        },
    ),
]

# ---------------------------------------------------------------------------
# 3) 角色权限：不同角色可见的表不同（越权拦截演示）
# ---------------------------------------------------------------------------
DEMO_ROLE_PERMISSIONS: dict[str, set[str]] = {
    "analyst": {"dwd_orders", "dim_product", "dws_sales_daily"},
    "intern": {"dwd_orders"},  # 实习生不可访问汇总表/商品维表
}

# ---------------------------------------------------------------------------
# 4) 演示 SQLite 数据（示例数据，非真实业务数据）
# ---------------------------------------------------------------------------
SEED_SQL = """
CREATE TABLE dwd_orders (
    order_id INTEGER, product_id INTEGER, customer_id INTEGER,
    order_amount REAL, paid_amount REAL, status INTEGER,
    order_date TEXT, created_at TEXT
);
CREATE TABLE dim_product (
    product_id INTEGER, product_name TEXT, category TEXT, brand TEXT
);
CREATE TABLE dws_sales_daily (
    order_date TEXT, gmv REAL, paid_gmv REAL, order_cnt INTEGER
);
INSERT INTO dim_product VALUES
    (101, '无线耳机', '电子', 'A品牌'),
    (102, '棉质T恤', '服饰', 'B品牌'),
    (103, '咖啡豆', '食品', 'C品牌');
INSERT INTO dwd_orders VALUES
    (1, 101, 1001, 299.0, 279.0, 2, '2026-01-10', '2026-01-10 09:12:00'),
    (2, 102, 1002, 99.0,  89.0,  2, '2026-01-10', '2026-01-10 10:30:00'),
    (3, 103, 1003, 58.0,  0.0,   1, '2026-01-11', '2026-01-11 11:05:00'),
    (4, 101, 1004, 299.0, 0.0,   4, '2026-01-11', '2026-01-11 15:45:00'),
    (5, 102, 1005, 99.0,  89.0,  2, '2026-01-12', '2026-01-12 08:20:00');
INSERT INTO dws_sales_daily VALUES
    ('2026-01-10', 398.0, 368.0, 2),
    ('2026-01-11', 357.0, 0.0,   2),
    ('2026-01-12', 99.0,  89.0,  1);
"""


def build_demo_semantic_layer() -> SemanticLayer:
    return SemanticLayer(DEMO_COLUMNS, DEMO_METRICS)


def build_demo_executor(max_rows: int = 200) -> SQLExecutor:
    return SQLExecutor.from_memory(SEED_SQL, max_rows=max_rows)


def build_demo_service(
    max_rows: int = 200,
    top_k: int = 12,
    llm: LLM | None = None,
) -> Text2SQLService:
    """一键装配完整问数服务（默认 MockLLM 离线；可注入真实 LLM）。"""
    semantic = build_demo_semantic_layer()
    linker = SchemaLinker(DEMO_COLUMNS, semantic=semantic, top_k=top_k)
    validator = SQLValidator(
        known_tables={"dwd_orders", "dim_product", "dws_sales_daily"},
        role_permissions=DEMO_ROLE_PERMISSIONS,
    )
    return Text2SQLService(
        semantic=semantic,
        linker=linker,
        llm=llm or MockLLM(),
        validator=validator,
        executor=build_demo_executor(max_rows=max_rows),
    )


def build_service_from_settings(
    settings: object | None = None,
    max_rows: int | None = None,
    top_k: int | None = None,
) -> Text2SQLService:
    """按环境变量或 .env 构造服务：默认 mock；T2SQL_LLM_PROVIDER=openai 时调用真实模型。

    需要设置的变量：T2SQL_LLM_PROVIDER=openai、T2SQL_LLM_BASE_URL（如
    https://api.deepseek.com）、T2SQL_LLM_MODEL（如 deepseek-chat）、
    T2SQL_LLM_API_KEY。密钥勿写入仓库。
    """
    from text2sql.config import Settings, get_settings

    if settings is None:
        settings = get_settings()
    assert isinstance(settings, Settings)
    return build_demo_service(
        max_rows=max_rows if max_rows is not None else settings.max_result_rows,
        top_k=top_k if top_k is not None else 12,
        llm=build_llm(settings),
    )
