# 课程汇报 · 从一次观察到一份可核对的报告

## 研究问题

当照护者只掌握不完整的描述和设备读数时，交互系统能否主动补问、区分未知与否定、在需要时停止采集，并呈现可追溯的信息边界？评估对象是软件行为，不测诊断准确率。

```mermaid
flowchart TD
  UI[React / TypeScript / Tailwind] --> API[FastAPI · Pydantic]
  Sim[软件模拟面板] --> O[统一观测接口]
  Dev[待接线的设备适配器] -.-> O
  O --> V[身份、时间、去重、设备、年龄、单位、质量]
  V --> SM[Python 状态机]
  API --> SM
  SM --> Gate{每轮风险筛查}
  Gate -->|危险| Stop[立即中断并提示 120]
  Gate -->|信息不足| Q[按场景问询 最多 5 轮]
  Q --> Gate
  Gate -->|可继续| F[按月龄筛选 SQLite FTS5]
  F --> Plan[检测计划]
  Plan --> O
  SM -->|普通档案主诉| M[本地 Qwen 受限分类]
  M -->|枚举结果| Q
  SM --> R[结构化报告]
  Stop --> R
  R --> S{会话类型}
  S -->|档案| DB[(SQLite)]
  S -->|访客| RAM[临时内存]
  DB --> T[趋势、报告、运行中提醒]
```

## 一条案例如何走完

1. 保存生日快照，按北京时间与检测日计算整月和天数。状态使用 chief、danger、hydration、breath、duration、green、measure、report 表达。每轮先识别危险词，再更新主诉。12 个月内有单独的保守路径。
2. 首轮使用年龄适配的标签查找参考条目。模型只读取本轮合成主诉和来源编号。结构化语法限定四种主题，校验失败立即弃用。多主题时可调整候选问题次序或增加核实项。异步结果可能在下一轮后才到达，不用于改写已出报告。模型繁忙、断线、超时或不可用时仍保留显式规则。访客跳过模型。
3. 问完后再次检索。SQLite FTS5 搜索本地书目与自拟中文主题标签，按年龄过滤。没有复制指南段落，未做向量相似性排序或自动解读全文。无依据时不生成低风险结论。
4. 设备提交同一事件格式。事务写入观测与最新状态。无效或未知信号最多重试一次。紧急规则覆盖正常读数和个人基线。完成后返回支持信息、未知项、提示、证据和报告。所有风险映射均为未审核的课程策略。
5. SQLite 的 children 表用 UUID 主键和 JSON 正文保存资料。conditions、allergies、vaccinations、medications、observations、encounters、reports、attachments、reminders 含 child_id 外键并级联删除。devices 和 evidence_sources 只存共享的设备与来源定义。访客在进程内存中按独立令牌分区。退出立即删除，失联后闲置 30 分钟失效，每分钟清理。强制断电时内存随进程消失。

## 模型决策

实机 16 GB 内存、RTX 4060 8188 MiB。为降低安装成本和显存依赖，采用 [Qwen3-0.6B Q8_0](https://huggingface.co/Qwen/Qwen3-0.6B-GGUF) 与 node-llama-cpp 的 CPU 后端。直接使用模型，无训练。候选 [Qwen3-8B](https://huggingface.co/Qwen/Qwen3-8B) 与 [HuatuoGPT-3-8B](https://huggingface.co/FreedomIntelligence/HuatuoGPT-3-8B) 模型卡均列 Apache-2.0，可通过本机兼容服务设置 MODEL_URL 和 MODEL_NAME。两者尚无本机横评。更大参数规模不能作为安全证明。

云端规划使用支持 chat/completions 与 JSON Schema 的适配器。GPT-6.2 Sol 与当地可用的合规服务需先由用户核实供应商、模型标识和授权。没有密钥、合规认定或付费授权，未实调。应用拒绝外部模型地址，独立探针只允许内置合成文本。未依赖 HuatuoGPT-o1 的推理过程，也不输出模型内部推理。

## 展示重点

先演示呼吸和消化两种问题顺序，再用同一正常读数叠加严重症状，展示优先级。最后切换访客并删除临时会话，解释为什么缺少可核实依据时需要弃权。局限包括中文口语漏识别、模型分类不稳定、专业评估前提无法自行核验和真实传感器误差未知。
