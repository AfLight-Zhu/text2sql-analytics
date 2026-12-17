# 变更记录

本项目遵循语义化版本（SemVer）。

## 0.2.0 (2026-12-17)

- feat: 新增 `OpenAICompatLLM`（OpenAI 兼容 `/chat/completions`，可接 DeepSeek / OpenAI），与 `MockLLM` 实现同一 `LLM` 协议
- feat: `build_llm(settings)` 工厂与 `build_service_from_settings()` 按环境变量切换 mock / 真实模型
- feat: `examples/basic_ask.py` 默认走 mock，设置 `T2SQL_LLM_PROVIDER=openai` 后自动使用真实模型生成 SQL 与解释
- test: 新增 8 个离线测试（mock HTTP）覆盖 prompt 注入、代码围栏剥离、错误映射与工厂选择，共 39 passed
- docs: `.env.example` 与 README 补充 DeepSeek 接入示例（仅占位，不含密钥）

## 0.1.0 (2026-03)

- feat: 完成 Text-to-SQL 全链路（Schema Linking → 语义层注入 → SQL 生成 → 安全校验 → 执行 → 解释）
- feat: 语义层支持字段别名归一、枚举值映射与同一指标多口径消歧
- feat: SQL 安全校验（只读白名单、危险语句拦截、堆叠注入防护、表级权限、系统表防护）
- feat: Schema Linking 多源打分 + Top-K 截断，降低大字段目录的 prompt 噪声
- test: 31 个离线单测，覆盖语义层、Schema Linking、安全校验、执行器、端到端与 API
- docs: 补充架构说明、快速开始、排障指南与示意图
