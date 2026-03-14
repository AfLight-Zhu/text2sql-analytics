"""脚本：导出演示语义层字段目录为 JSON，便于审阅/版本管理。

运行： python scripts/demo_data.py > field_catalog.json
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from text2sql.demo import DEMO_COLUMNS, DEMO_METRICS  # noqa: E402


def main() -> None:
    catalog = {
        "note": "示例数据（demo）：精简版字段目录，真实项目约 600+ 字段",
        "columns": [c.model_dump() for c in DEMO_COLUMNS],
        "metrics": [m.model_dump() for m in DEMO_METRICS],
    }
    print(json.dumps(catalog, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
