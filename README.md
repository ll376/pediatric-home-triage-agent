# 小芽 XIAOYA · V2 研究开发版

本机中文儿童健康预检交互原型，覆盖 0 至未满 13 岁的合成档案。**只用于课程演示和工程评估。不可输入真实儿童信息，不用于实际就医决策。** 医学规则未经儿科审核。遇到真实紧急情况应立即拨打 120 或就近急诊，不等待本程序。

当前分支为开发评审版，保留 [v0.1.1](https://github.com/ll376/pediatric-home-triage-agent/tree/v0.1.1) 稳定线。两者使用不同端口、前端产物和数据库。没有自动复制旧档案。V2 的专业模型完全本地运行，无需云端密钥。

## Windows 上运行

1. 使用 Windows x64、Python 3.12、Node.js 24、系统 curl 及 tar。开发机可复用已有运行时。首次联网安装、下载约 5.03 GB 的 8B 量化权重，分片合并需要另留约 5 GB 临时空间。模型不随仓库分发。
2. 双击 **Start.cmd**。等启动窗口显示服务地址，保持窗口打开。访问 [网页](http://127.0.0.1:8767/)、[独立 API 文档](http://127.0.0.1:8767/docs)。仅监听本机。不要转发到公网或局域网。若已在运行，启动器会打开已有页面。
3. 进入「设置」，核对提供商和硬件。点击「测试实际响应」会对固定合成输入发出一次真实请求。常规问诊使用当前档案与每轮新信息。设备与试剂均为模拟。
4. 初次使用选择「使用示例档案」。输入下表合成主诉，按真实情况模拟回答。检测任务随模型与证据变化，跟随当前卡片操作即可。报告可展开依据、打印或下载 JSON。访客不保存档案，不调用模型。

场景 | 可直接输入的合成主诉 | 操作和预期
---|---|---
呼吸 | 今天咳嗽、鼻塞，呼吸平稳 | 核对危险表现后提交模拟呼吸频率与血氧。读数不能单独排除风险
发热 | 今天发烧，精神好，喝水正常，尿量正常 | 选择均无且能喝下，在三岁合成档案提交模拟体温 38.3。展示受限观察分支
消化 | 昨天腹泻，吐了两次 | 核对饮水、尿量和血便。测温后查看胃肠炎待鉴别与缺失信息
抗原 | 昨天咳嗽，呼吸正常，同班接触RSV | 提交生命体征后出现境外试剂模拟。选择阴性，检查报告保留阴性局限。可跳过缺失试剂
中断 | 今天咳嗽，呼吸平稳 | 收到第一项数据后输入「突然喘不过气」，后续检测取消。等待模型时也可直接点危险中断

## 运行与复现

在仓库根目录执行。切换权重前应先关闭原服务，避免旧端口被复用。模型服务独立启动时也需要单独关闭。默认启动使用 huatuo3，推理端口 18087。首次权重中断可重新启动续传。没有模型时页面明确标明回退。

~~~powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Start.ps1 -ModelName huatuo-o1
.\.venv\Scripts\python probe.py
.\.venv\Scripts\python demo.py
.\.venv\Scripts\python -m scripts.compare
.\.venv\Scripts\python -m pytest tests -q
node .tools/package/bin/npm-cli.js run build
node node_modules/@playwright/test/cli.js test
~~~

demo.py 在正在运行的本机库中新建一个合成档案和五份报告。compare 使用临时库和当前真实本机模型，结果写入 docs 下对应 JSON。浏览器回归使用 Edge、8766 独立临时测试库及断模配置。启动参数 -RulesOnly 会禁用模型，-Rebuild 重新安装依赖，-NoBrowser 不弹出浏览器。

## 评审入口

- [逐项验收与未通过项](ACCEPTANCE.md) · [实测报告](docs/TESTS.md) · [两模型对照](docs/MODELS.md)
- [课程汇报与系统架构](docs/ARCHITECTURE.md) · [接口与硬件接入](docs/API.md) · [安全范围](docs/SAFETY.md)
- [医学证据目录](docs/KNOWLEDGE.md) · [原始来源核验](docs/SOURCES.json) · [开源资源](docs/THIRD_PARTY.md) · [锁文件许可](docs/DEPENDENCIES.md)

云端可选。默认没有密钥或付费授权。仅允许在「设置」中选择受控提供商，输入本人有权使用的密钥并查询服务商模型列表。选择兼容 Chat Completions JSON 的模型，填写可信的单价上限和预算，勾选同意再应用。不得将此预算当作服务商硬限额。当前未实测付费云端。
