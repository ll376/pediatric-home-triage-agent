# V2 工程验收矩阵

截至 2026-12-16。状态“通过”仅限本轮复现场景。“部分”仍需补证，不能用于发布稳定医疗版本。当前为开发评审分支。

序号 | 原问题 | 状态与实现 | 证据
---|---|---|---
1 | 强制 CPU 和 0.6B | 通过，两个医学模型在 Vulkan 上实际加载，重启后有过 8B 请求超时，见故障记录 | docs/MODELS.md、inference/server.mjs
2 | 仅四分类 | 通过，约束为症状、相关史、问询、检测、解释、方向、报告重点和引用 | backend/provider.py、两份推理 JSON
3 | 只检索书目 | 通过，年龄过滤、稀疏向量与 FTS5 联合检索正文 | test_registry
4 | 原文切片为零 | 部分，30 条自撰摘要及 1 条 CDC 事实短引。未建设大规模许可全文库 | docs/SOURCES.json、backend/abstracts.txt
5 | 模型没有依据正文 | 通过，实际发送检索内容，RSV 用例核对来源短引 | test_summary_in_request、demo.py
6 | 固定问卷 | 部分，按缺项、模型排序、症状、病史与测量事件动态选择，文案仍由有限模板生成 | test_interleave、test_suggestion_confirmation
7 | 自然语言不稳定 | 部分，支持有限多症状、时间、否定和纠正，未验证开放中文 | test_natural、test_correct_and_replan、test_multi_negation_and_correction
8 | 快捷项不等价 | 通过已测表达，共用事实提取器 | test_synonym
9 | 固定检测列表 | 通过已测能力，根据年龄、证据、设备、症状、病史、接触、时长、读数与质量筛选 | test_availability、test_history_counterfactual
10 | 模型不参与规划 | 通过，模型可调整合规同优先级项目 | 8B 哮喘例先血氧，7B 先呼吸计数
11 | 只在最后评估 | 通过，消息、设备及抗原回传后重新规划，危险中断 | test_interleave、test_interrupt_after_normal、test_kit、test_additional_interruption
12 | 38.1 专用演示分支 | 通过，多个读数、同义主诉覆盖。合成观察窗口未临床验证 | test_no_fixture、test_no_general_green_branch
13 | 随意升档 | 通过已测病史，普通疫苗和无关记录不变 | test_history_counterfactual、test_history_and_reminder_crud
14 | 回包时序改变风险 | 通过，模型锁外调用，修订号与风险双检查 | test_stale_inference
15 | IVD 无动态任务 | 研究模拟通过，国内真实家庭推荐未开放 | test_kit、test_no_routine_kit、浏览器抗原用例
16 | 生命体征年龄解释 | 部分，已实现分龄警示与弃权，未覆盖完整年龄百分位、血压成对解释及设备精度 | test_age_scoped_readings、test_neonatal_age_exact_day
17 | 不足原因混同 | 通过已测故障，信息、证据、设备及模型状态分开 | test_conflicting_sources、test_no_evidence、test_model_fault
18 | 疾病鉴别能力未经验证 | 未通过临床验证，只有受控方向和资料缺口，禁止宣传为鉴别诊断 | docs/SAFETY.md、两模型 JSON

[工程测试](docs/TESTS.md) · [外部依赖和已知限制](docs/STATUS.md)。未提供授权云密钥、设备协议及儿科专业审核，保留 v0.1.1，禁止标为 V2 稳定版。
