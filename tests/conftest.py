"""公共 pytest fixture：全部离线，无需网络或真实 LLM。"""

import pytest

from text2sql.demo import (
    DEMO_COLUMNS,
    build_demo_executor,
    build_demo_semantic_layer,
    build_demo_service,
)
from text2sql.schema.linker import SchemaLinker
from text2sql.sql.validator import SQLValidator


@pytest.fixture
def semantic():
    return build_demo_semantic_layer()


@pytest.fixture
def linker(semantic):
    return SchemaLinker(DEMO_COLUMNS, semantic=semantic, top_k=8)


@pytest.fixture
def validator():
    return SQLValidator(
        known_tables={"dwd_orders", "dim_product", "dws_sales_daily"},
        role_permissions={
            "analyst": {"dwd_orders", "dim_product", "dws_sales_daily"},
            "intern": {"dwd_orders"},
        },
    )


@pytest.fixture
def executor():
    ex = build_demo_executor()
    yield ex
    ex.close()


@pytest.fixture
def service():
    svc = build_demo_service()
    yield svc
    svc.executor.close()
