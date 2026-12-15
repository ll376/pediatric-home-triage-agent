# 小芽 · 儿童居家预检 Agent

面向 0 至未满 13 岁的中文人机交互课程研究原型。**只允许手工合成病例。规则未经专业审核，不用于真实儿童，不提供诊断、处方或剂量。** 发现真实紧急情况请立即拨打 120 或就近急诊，不等待软件响应。

## Windows 本机启动

1. Windows x64，推荐 Python 3.12 x64、Node.js 24 x64、系统 curl 与 tar。若从新电脑安装，先安装 [Python](https://www.python.org/downloads/windows/) 和 [Node.js](https://nodejs.org/)。开发机复用了已有的运行时。首次需联网下载依赖和约 640 MB 模型，无需 API 密钥。
2. 在项目根目录双击 **Start.cmd**，或在 PowerShell 运行 `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Start.ps1`。保持启动窗口打开。访问 [本机网页](http://127.0.0.1:8765/) 和 [交互 API 文档](http://127.0.0.1:8765/docs)，使用 Ctrl+C 退出。仅监听回环。没有局域网认证，不应转发端口或开放公网。
3. 初次使用点击“使用示例档案”生成 3 岁合成儿童，或切换到访客，输入虚构生日。已有“小禾（合成）”时可直接查看历史报告。脚本会读取依赖锁定标记，变更前端后自动构建。修复安装可在停止后传入 `-Rebuild`。省略浏览器用 `-NoBrowser`。无需模型时用 `-RulesOnly`，模型请求会显示不可用。
4. 默认地址已占用时不要重复开启。观察到接口无法访问时检查启动终端、网络、Python 版本及模型哈希。依赖使用清华 PyPI 镜像并回退至 PyPI。离线首次下载失败必须先补齐依赖。模型无法下载时保留规则流程。项目不提供公网医疗服务。

## 三分钟演示

- 选择“开始预检”，选咳嗽、均无且能喝下、呼吸如常、今天开始。依次提交模拟呼吸频率与血氧。读数进入报告和趋势，缺乏充分依据时显示“无法评估”。
- 选择腹泻或呕吐，观察问询切换到饮水、尿量与腹痛。选择尿少将提前建议就医。若选择无异常，可以继续记录体温。
- 选择发热，使用虚构的已核对全绿情景和默认模拟数据体验受限观察分支。严禁把该选项用于真实判断。
- 输入“嘴唇发紫，呼吸困难”，系统立即中断且不调用模型。进入访客模式重复，退出后确认没有新档案或访客报告。
- 独立“模拟面板”支持断线、无效信号、年龄不适配和再次提交。手动记录抗原时请填写全部合成试剂信息。

在正式服务运行时，可用 `.\.venv\Scripts\python demo.py` 复现四条真实链路。每次会新建一个演示档案并保留报告。单独测本机模型用 `.\.venv\Scripts\python probe.py`。云探针仅处理三条内置合成文本，默认关闭。勿设置付费开关或向应用提供真实资料。

## 开发与验收

在根目录运行下列命令。先通过启动器安装或自行创建虚拟环境、安装 requirements.txt 并执行 npm ci。浏览器验收使用 Edge，测试服务会自动监听 8766 并使用独立合成库，禁止手工占用该端口。

```powershell
.\.venv\Scripts\python -m pytest -q
node .tools/package/bin/npm-cli.js run build
node .tools/package/bin/npm-cli.js test
.\.venv\Scripts\python -m uvicorn backend.main:app --host 127.0.0.1 --port 8765 --no-access-log
```

独立后端不依赖前端构建，没有 dist 时仅提供 API。Vite 开发模式运行 `npm run dev`，转发 /api 到 8765。所有环境均只用一个 API 进程，避免访客会话分散。CI 无密钥、无云端推理，使用合成数据。版本锁在 requirements.txt、package-lock.json 和 inference/package-lock.json。

## 资料导航

- [架构、模型选型与课程汇报](docs/ARCHITECTURE.md)
- [接口示例与设备接入](docs/API.md)
- [医学安全、证据与不适用项](docs/SAFETY.md)
- [测试、费用和失败记录](docs/TESTS.md)
- [完成清单和已知限制](docs/STATUS.md)
- [许可和复用边界](docs/THIRD_PARTY.md) · [锁定依赖清单](docs/DEPENDENCIES.md)

源码采用 MIT 许可。权重、第三方程序、指南全文、数据库和上传原件不随仓库发布。
