# V3.1 需求追踪
按原任务书 20 章编号。章内原始行用 V31-章号-L行号 唯一定位，行号取本机完整任务书，原始委托内容仅本地留存。测试名在 tests 目录，逐次结果见 reports/metrics.json。

| 编号 | 要求 | 实现 | 验证 | 状态 | 证据 |
|---|---|---|---|---|---|
| V31-01 | 管理与基线 | Git 开发分支、docs/V31_PROGRESS.md | V3 标签、原始 244 项 | 完成 | [记录](V31_PROGRESS.md) |
| V31-02 | 机械开场 | backend/triage.py、pediatric.py | test_school、test_gap | 完成 | [记录](V31_ACCEPTANCE_REPORT.md) |
| V31-03 | 事件编排 | backend/main.py、triage.py、episodes.py | test_nonanswer_and_unknown_report、test_stale_inference | 完成 | [记录](V31_DECISIONS.md) |
| V31-04 | 个人上下文 | backend/main.py、prompts.py | test_scope_in_profile、test_age_edit | 部分，历史仅按相关主题压缩 | [记录](V31_DECISIONS.md) |
| V31-05 | 年龄适配 | backend/pediatric.py、safety.py | test_context、test_observer、test_age | 部分，年龄阈值未审 | [记录](V31_SAFETY.md) |
| V31-06 | 缺项与预算 | backend/pediatric.py、triage.py | test_budget、test_not_repeating | 部分，必要性未独立复核 | [记录](V31_KNOWN_LIMITATIONS.md) |
| V31-07 | 危险语义 | backend/facts.py、safety.py | test_immediate、test_scope、test_unknown_fields | 固定集完成，开放语义未验 | [记录](V31_SAFETY.md) |
| V31-08 | 专业模型 | backend/provider.py、inference/server.mjs | test_model_fault、固定及动态真实推理 | 部分，端到端未达 99% | [记录](V31_MODEL.md) |
| V31-09 | 提示版本 | backend/prompts.py、reports/prompt_samples.json | evaluation/catalog.py、case 1/3/4 | 部分，组合提示 | [记录](V31_MODEL.md) |
| V31-10 | 知识检索 | backend/evidence.py、abstracts.txt、semantic.py | evaluation/rag.py、test_expiry、test_region | 部分，资料和支持率审核未完成 | [记录](V31_RAG.md) |
| V31-11 | 检测能力 | backend/planner.py、adapter.py | test_simulated、test_device_contract | 研究模拟完成，真实设备未验 | [记录](V31_SAFETY.md) |
| V31-12 | 页面与研发追踪 | web/main.tsx、backend/main.py | browser.spec.ts、test_older_session | 部分，授权面板完整交互未专项验收 | [记录](V31_DECISIONS.md) |
| V31-13 | 全生命周期 | web/Episodes.tsx、backend/routes.py | test_visit_to_archive、lifecycle.spec.ts | 合成主路径通过 | [记录](V31_ACCEPTANCE_REPORT.md) |
| V31-14 | LoRA | training/experiment.py、configs/lora.json | reports/lora.json | 仅预检，未训练 | [记录](V31_MODEL.md) |
| V31-15 | 测试 A–J | tests、evaluation、datasets | suite、browser31、live31、rag | 部分，200 组，缺长期压力与专业复核 | [记录](V31_ACCEPTANCE_REPORT.md) |
| V31-16 | 20 个锚点 | evaluation/anchors.txt、tests | 见下表 | 工程路径完成 | [记录](V31_ACCEPTANCE_REPORT.md) |
| V31-17 | 量化验收 | evaluation/quality.py、reports/metrics.json | 固定与动态回放 | 部分，稳定性未通过 | [记录](V31_MODEL.md) |
| V31-18 | 27 项交付 | README、脚本、reports、docs | 五个 Windows 入口 | 研究预览，未全部验收 | [记录](V31_ACCEPTANCE_REPORT.md) |
| V31-19 | 分阶段执行 | docs/V31_PROGRESS.md | 阶段日志与回归 | 完成主要阶段 | [记录](V31_PROGRESS.md) |
| V31-20 | 最终说明 | README、docs、reports | 已知限制与交付核查 | 部分，非临床发布 | [记录](V31_KNOWN_LIMITATIONS.md) |

## 指定交互核对

第 13 至 20 项要结合实际操作检验，固定回放使用对应起始输入。

| 锚点 | 内容 | 验证 |
|---|---|---|
| CASE-001 | 学龄咳嗽 | test_school |
| CASE-002 | 婴儿观察 | test_context |
| CASE-003 | 腹痛 | test_gap |
| CASE-004 | 信息复用 | test_gap |
| CASE-005 | 腹泻否认呕吐 | test_gap |
| CASE-006 | 并列否定 | test_scope |
| CASE-007 | 转折紧急 | test_stop |
| CASE-008 | 家长担忧 | test_other + 固定回放 |
| CASE-009 | 未知呼吸 | test_escalate_when_uncertain |
| CASE-010 | 已测温度 | lifecycle.spec.ts |
| CASE-011 | 温度纠正 | test_correct |
| CASE-012 | 同班接触 | test_other + 固定回放 |
| CASE-013 | 无效抗原 | test_simulated |
| CASE-014 | 模型中断 | test_disabled_and_missing_refs + browser.spec.ts |
| CASE-015 | 证据不足 | test_disabled_and_missing_refs |
| CASE-016 | 儿童隔离 | test_isolation_delete |
| CASE-017 | 提供充分信息 | 固定回放 17 首轮结束 |
| CASE-018 | 拒绝继续 | test_known_results |
| CASE-019 | 紧急锁定 | test_stop |
| CASE-020 | 归档导出 | test_visit_to_archive + lifecycle.spec.ts |
