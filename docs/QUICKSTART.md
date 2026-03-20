# 快速开始

## 1. 环境要求

- Python 3.10+（开发验证版本：3.13）
- 无需任何数据库服务：演示用 SQLite 内存库
- 无需 API Key：默认使用离线 MockLLM

## 2. 安装依赖

```bash
cd text2sql-analytics
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate
pip install -r requirements.txt
```

## 3. 配置（可选）

默认零配置即可运行（mock 模式）。如需接入真实模型，复制占位配置后填写：

```bash
cp .env.example .env
# 编辑 .env：设置 T2SQL_LLM_PROVIDER=openai 与 T2SQL_LLM_API_KEY
```

`.env.example` 仅含占位值，切勿提交真实密钥。

## 4. 运行演示

```bash
# 示例1：端到端问数（问题 → SQL → 执行 → 解释）
python examples/basic_ask.py

# 示例2：语义层消歧 + SQL 安全校验
python examples/semantic_disambiguation.py

# 导出演示字段目录 JSON
python scripts/demo_data.py
```

## 5. 验证测试

```bash
python -m pytest -q
# 预期：31 passed
```

如需查看详细用例：

```bash
python -m pytest -o addopts="" -v
```

## 在代码中使用

```python
from text2sql.demo import build_demo_service
from text2sql.models import QueryRequest

service = build_demo_service()
result = service.ask(QueryRequest(question="查询实付销售额"))
print(result.sql, result.rows, result.explanation)
service.executor.close()
```
