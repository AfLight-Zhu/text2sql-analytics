"""示例1：端到端问数演示（SQLite 内存库）。

默认走离线 MockLLM；设置 T2SQL_LLM_PROVIDER=openai 及 T2SQL_LLM_BASE_URL /
T2SQL_LLM_MODEL / T2SQL_LLM_API_KEY 后自动切换为真实 OpenAI 兼容模型（如 DeepSeek）。

运行： python examples/basic_ask.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from text2sql.demo import build_service_from_settings
from text2sql.models import QueryRequest

QUESTIONS = [
    "查询实付销售额",
    "统计已支付订单数",
    "各商品的订单数",
]


def main() -> None:
    service = build_service_from_settings()
    for question in QUESTIONS:
        result = service.ask(QueryRequest(question=question))
        print("=" * 60)
        print(f"问：{result.question}")
        print(f"生成 SQL：{result.sql}")
        print(f"选中字段：{', '.join(result.selected_columns)}")
        if result.metrics_resolved:
            print(f"指标口径：{result.metrics_resolved}")
        print(f"结果（{result.row_count} 行）：{result.rows}")
        print(f"解释：{result.explanation}")
        for warning in result.warnings:
            print(f"⚠ {warning}")
    service.executor.close()


if __name__ == "__main__":
    sys.exit(main())
