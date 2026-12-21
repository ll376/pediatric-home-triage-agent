# 小芽 XIAOYA · V3.1 儿童健康事件研究原型

只使用合成病例。未经专业临床审核，不能用于真实患者、确诊、处方或家庭检测指导。网页与 API 仅监听本机，GitHub 提供源码。

[打开本机网页](http://127.0.0.1:8774/) · [质量报告与回放](http://127.0.0.1:8774/quality) · [API](http://127.0.0.1:8774/docs) · [本轮验收](docs/V31_ACCEPTANCE_REPORT.md) · [限制](docs/V31_KNOWN_LIMITATIONS.md)

## 医学知识库工作台

双击 [知识库.cmd](知识库.cmd)，打开 [本机管理页](http://127.0.0.1:8781/)。[中文分类、入库和回滚说明](knowledge_base/README.md)。此模块仅供文献管理和研究检索，独立于预检决策。

## Windows 启动

Windows x64，Python 3.12，Node.js 24，系统 curl、tar。双击 **Start.cmd**，保留启动窗口。首次安装需联网下载锁定依赖、BGE 编码器与 HuatuoGPT-3-8B 的 Q4_K_M 量化文件，权重约 5.03 GB，另预留合并空间。已有权重校验后复用。首次加载较慢，可在设置中点「测试实际响应」。本地 18087 负责推理，模型离线时会注明功能受限。访客不调用模型。默认不调用付费服务。

首次运行将原 V3 数据库只读备份至独立的 `.runtime/xiaoya-v31.db`，没有 V3 才尝试 V2。已有目标文件不覆盖。新旧数据之后各自更新。导入的未完成历史对话保留原协议。要体验新逻辑请点「新建健康事件」或展开体验中心。旧版见 [V3 标签](https://github.com/ll376/pediatric-home-triage-agent/tree/v3.0.0-preview.1)。回滚时停止新版，用另一个工作目录检出原标签，保留旧库，勿复制覆盖。截图与回放只放合成资料。

## 课堂演示

1. 首页展开「合成病例体验中心」，点「11 岁半 · 咳嗽」。系统创建独立合成档案并发送首句。试答「呼吸正常，没有发烧，咳嗽两天」，观察后续缺项。换「9 岁 · 腹痛」对比首问。
2. 在已建档儿童下选「我先做检测」，提交模拟体温 36.6 ℃。再说「昨天开始咳嗽，同班接触甲流」。跟随问题填写合成事实。若出现甲流模拟卡，选阳性提交，可进入就医记录。可通过「切换到检测」主动补充。真实硬件未联调。
3. 在健康事件里选「我已就医，补充报告」。使用[旧版演示材料](http://127.0.0.1:8774/delivery.html)中的合成 PNG 或手动录入合成反馈，核实后确认。更新康复记录，确认恢复，归档再导出。中文图片识别依赖 Windows OCR，扫描型 PDF 无法保证识别。
4. 新建事件输入「没有发烧，但是现在呼吸非常费力」。应立即显示安全中断，普通问询和检测取消。勿输入真实信息。

## 一键复测

| 入口 | 行为 |
| --- | --- |
| Start.cmd | 启动 8774。命令行加 -NoBrowser 可不打开浏览器，-RulesOnly 用于离线降级。切换运行模式前先停现有实例 |
| Run-Tests.cmd | Pytest、TypeScript、Vite、Playwright。需要本机 Edge 和空闲 8766。隔离合成库 |
| Run-Evaluation.cmd | 30 道检索题、训练条件、200 组固定与动态规则回放、生成 HTML |
| Run-Replay.cmd | 从 Git 标签读取原版并与新版执行相同 200 组固定输入。需要完整 Git 标签，源码压缩包没有 Git 历史 |
| Open-Reports.cmd | 在浏览器打开最近一次本机验收报告 |

命令行可在项目目录执行以下独立任务。模型回放期间不要并发占用同一个推理服务。回放保存在 `.tools/replays`。质量页使用本地最近一次结果，缺少的批次会标出。网页测试使用 8775 空闲端口和专用临时库。

~~~powershell
.\Run-Replay.cmd --original --model --repeat 2
.\Run-Replay.cmd --model --repeat 2
.\Run-Replay.cmd --model --dynamic --sample
.\.venv\Scripts\python scripts/live_acceptance.py
.\.venv\Scripts\python evaluation/quality.py
~~~

开发模式默认关闭。在本人电脑启动前设置进程环境变量 XIAOYA_DEV_TOKEN 为不少于 24 位随机口令，打开 [研发模式](http://127.0.0.1:8774/?dev=1)，在合成档案的预检或报告页授权查看决策。口令不放到 URL。XIAOYA_MAX_QUESTIONS 可设 1 至 5，默认 5，紧急筛查独立运行。非公开服务，普通 API 与档案选择不提供多用户身份认证。

## 实现与证据

[技术说明与架构图](docs/V31_DECISIONS.md) · [进度](docs/V31_PROGRESS.md) · [需求追踪](docs/V31_REQUIREMENTS_TRACEABILITY.md) · [API 契约](docs/API.md) · [第三方资源](docs/THIRD_PARTY.md) · [依赖清单](docs/DEPENDENCIES.md) · [医学资料目录](reports/sources.json) · [检测工具规格](reports/tools.json) · [实验检查](reports/lora.json)

当前开发分支为 `feature/xiaoya-v3.1-specialized-agent`。原有 V2、V3 文档及 public 下的两份旧演示页保留供历史对照，本轮数据以 reports 和 V31 文档为准。
