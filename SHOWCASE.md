# 小芽 XIAOYA · 儿童居家预检研究原型

**课程作品 · V2 界面实拍与源码导览**　仅用合成病例。此页供浏览，不能在线问诊。原型未经临床验证。

[系统架构图](docs/ARCHITECTURE.md) · [模型实测](docs/MODELS.md) · [验收情况](ACCEPTANCE.md) · [本地运行](README.md)

## 从孩子的表现开始

照护者选择合成档案「芽芽」，可以开始一次预检，也可以只记录一项测量。首页展示最近一次测量的来源和质量。

![小芽首页](showcase/home.png)

## 为什么会出现甲流抗原卡？

在三岁合成病例中输入「昨天咳嗽，呼吸正常，同班接触甲流」。系统追问危险表现，接收两项模拟读数后，才显示下方的模拟检测任务。把接触史改成「没接触过甲流」，这个案例就不应再出现同一张卡。

这张截图来自主动关闭模型的浏览器回归测试，展示规则回退。真实模型参与规划的记录见 [8B 对照数据](docs/huatuo3.json)。试剂仅作模拟，未核实国内家庭使用资格。

![模拟检测任务](showcase/ivd.png)

## 看懂项目的 62 个文件

设计同学可以先看 web 和 docs。技术评审建议从 backend/triage.py、planner.py 和 safety.py 入手，再结合 tests 核对实际行为。

下表对应 [V2 代码版本](https://github.com/ll376/pediatric-home-triage-agent/tree/723d3b6a36d77eadd7eada5abe3f731f7632c185)。本展示分支另外增加 SHOWCASE.md 和 showcase 里的两张截图。

文件 | 作用
---|---
[.env.example](.env.example) | 环境变量占位示例
[.github/workflows/test.yml](.github/workflows/test.yml) | GitHub 自动化测试流程
[.gitignore](.gitignore) | 排除密钥、模型和本机数据
[ACCEPTANCE.md](ACCEPTANCE.md) | 18 项原始问题与修复状态
[LICENSE](LICENSE) | 原创代码许可
[PLAN.md](PLAN.md) | 开发计划
[PROGRESS.md](PROGRESS.md) | 开发与回归记录
[README.md](README.md) | 启动说明与五例演示
[Start.cmd](Start.cmd) | Windows 双击启动入口
[Start.ps1](Start.ps1) | 安装依赖、构建网页、启动模型与服务
[backend/__init__.py](backend/__init__.py) | 声明 Python 后端包
[backend/abstracts.txt](backend/abstracts.txt) | 医学摘要和短引正文
[backend/adapter.py](backend/adapter.py) | 外接设备适配接口，尚未实物联调
[backend/evidence.py](backend/evidence.py) | 建立索引和混合检索
[backend/main.py](backend/main.py) | 网页与设备共用的 API、会话和数据隔离
[backend/parse.py](backend/parse.py) | 本机报告文件解析与校验
[backend/planner.py](backend/planner.py) | 检测清单、适用条件和优先级
[backend/provider.py](backend/provider.py) | 连接本地或云端模型，校验输出、统计用量
[backend/safety.py](backend/safety.py) | 危险信号、症状提取和分龄规则
[backend/sources.py](backend/sources.py) | 医学来源与适用范围登记
[backend/storage.py](backend/storage.py) | 本机 SQLite 数据表和读写
[backend/tools.py](backend/tools.py) | 工具输入输出检查及调用记录
[backend/triage.py](backend/triage.py) | 决定下一问、接收检测、重评风险和生成报告
[demo.py](demo.py) | 五个合成病例的运行脚本
[docs/API.md](docs/API.md) | 接口字段和硬件接入说明
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | 课程汇报和系统架构图
[docs/DEPENDENCIES.md](docs/DEPENDENCIES.md) | 依赖和许可证明细
[docs/KNOWLEDGE.md](docs/KNOWLEDGE.md) | 医学知识目录和检索过程
[docs/MODELS.md](docs/MODELS.md) | 两款模型性能对比
[docs/SAFETY.md](docs/SAFETY.md) | 医学安全边界
[docs/SOURCES.json](docs/SOURCES.json) | 资料解析核对结果
[docs/STATUS.md](docs/STATUS.md) | 已知限制
[docs/TESTS.md](docs/TESTS.md) | 工程测试和失败记录
[docs/THIRD_PARTY.md](docs/THIRD_PARTY.md) | 第三方开源资源
[docs/huatuo-o1.json](docs/huatuo-o1.json) | 7B 模型对照记录
[docs/huatuo3.json](docs/huatuo3.json) | 8B 模型对照记录
[fetch_model.py](fetch_model.py) | 兼容旧下载命令的入口
[index.html](index.html) | 网页入口
[inference/package-lock.json](inference/package-lock.json) | 推理依赖精确版本
[inference/package.json](inference/package.json) | 推理服务依赖声明
[inference/server.mjs](inference/server.mjs) | 在本机加载模型并生成结构化建议
[medical_weights.py](medical_weights.py) | 下载及校验医学模型权重
[package-lock.json](package-lock.json) | 网页依赖精确版本
[package.json](package.json) | 网页依赖和构建命令
[playwright.config.ts](playwright.config.ts) | 浏览器测试环境
[probe.py](probe.py) | 本机模型真实响应检查
[requirements.in](requirements.in) | Python 直接依赖
[requirements.txt](requirements.txt) | Python 安装版本清单
[run_server.py](run_server.py) | 服务就绪后打开浏览器
[scripts/check_release.py](scripts/check_release.py) | 发布前检查源码历史和敏感内容
[scripts/compare.py](scripts/compare.py) | 运行模型对照实验
[scripts/licenses.py](scripts/licenses.py) | 整理第三方许可
[scripts/verify_sources.py](scripts/verify_sources.py) | 检查医学来源能否解析
[tests/browser.spec.ts](tests/browser.spec.ts) | 电脑和手机尺寸的界面操作测试
[tests/test_flow.py](tests/test_flow.py) | 基础流程和档案隔离测试
[tests/test_v2.py](tests/test_v2.py) | V2 安全边界和反事实测试
[tsconfig.json](tsconfig.json) | TypeScript 类型检查配置
[vite.config.ts](vite.config.ts) | 网页构建配置
[web/Review.tsx](web/Review.tsx) | 检测卡、模型设置、知识库和报告组件
[web/Sprout.tsx](web/Sprout.tsx) | 小芽品牌插画
[web/main.tsx](web/main.tsx) | 主页面、预检对话和档案交互
[web/style.css](web/style.css) | 布局、色彩和手机适配
