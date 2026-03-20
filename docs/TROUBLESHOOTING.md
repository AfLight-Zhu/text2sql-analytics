# 常见问题排查

## Q1：执行 `python -m pytest` 报 `No module named text2sql`

源码在 `src/` 下，`pyproject.toml` 已配置 `pythonpath = ["src"]`。请确认在项目根目录运行 pytest；
若仍失败，可执行 `pip install -e .` 以可编辑模式安装包。

## Q2：环境变量未生效

配置类前缀为 `T2SQL_`（如 `T2SQL_LLM_PROVIDER`）。`get_settings()` 带 `lru_cache`，
进程内只加载一次；测试中要模拟不同配置，请在导入前设置环境变量，或清除缓存
`get_settings.cache_clear()`。

## Q3：设置为 openai 后启动报错

这是 fail-fast 设计：`T2SQL_LLM_PROVIDER=openai` 时必须提供非空 `T2SQL_LLM_API_KEY`
与 `T2SQL_LLM_MODEL`。演示与测试请保持默认 `mock`。

## Q4：某个问题生成的 SQL 为空或报错

演示用的 `MockLLM` 是规则式的，只覆盖 README 列出的几类示例问题；它是为了离线演示
"语义层注入 → 生成 → 校验 → 执行"链路，不是通用 NL2SQL 模型。接入真实 LLM 后即可支持开放问题。

## Q5：安全校验误拦截了合法 SQL

校验器刻意严格：只允许 `SELECT` / `WITH`，拒绝任何分号堆叠与危险关键字。
如需放宽表范围，请调整 `SQLValidator(known_tables=..., role_permissions=...)`；
不要通过删掉校验逻辑来"修复"。

## Q6：CI 中 ruff 报风格错误

本地运行 `ruff check src tests --fix` 自动修复，再 `ruff check src tests` 确认。
