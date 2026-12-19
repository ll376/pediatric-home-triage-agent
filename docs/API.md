# API 与设备接入 · V3 沿用契约

运行后打开 [OpenAPI](http://127.0.0.1:8773/docs)。[V3 健康事件、就医与归档接口](V3_ARCHITECTURE.md)。所有路径以 /api/v1 开头。只允许本机合成研究，归属头不是用户认证。无局域网或远程部署能力。默认不记录 HTTP 访问日志。

## 完整请求顺序

1. POST /children，示例为 {"nickname":"合成芽芽","birth":"2023-03-01","synthetic":true}。响应 id 用作 X-Child-ID。访客用 POST /guests，并同时传 X-Guest-Token，退出 DELETE /guests。
2. POST /encounters，发送 {}，或 {"unavailable":["甲流","spo2"]} 声明缺少设备。单项模式为 {"single":true}。响应 id 为本次会话。
3. POST /encounters/{id}/messages，发送 {"text":"昨天咳嗽，呼吸正常，同班接触甲流"}。根据 prompt 和 options 提问，允许自由输入。step 为 measure 时跟随 request。plan 是候选顺序，tasks 提供理由、优先级、依据与下一步，excluded 列出未安排原因。消息“跳过”只跳当前项，POST /encounters/{id}/finish 结束检测并保留缺失项。
4. POST /observations。下例须替换身份、填入本次预检当日且不晚于当前的带时区时间，每次新建唯一 observation_id。实际可运行示例见 [demo.py](../demo.py)。
~~~json
{
 "observation_id":"example-001","child_id":"替换为档案ID","encounter_id":"替换为会话ID",
 "device_id":"sim-01","type":"respiratory_rate","value":23,"unit":"次/分钟",
 "measured_at":"2026-12-16T10:00:00+08:00","source":"simulated",
 "quality":"valid","method":"合成静息计数","metadata":{}
}
~~~
5. 读取返回的下一步。可以重新进入问询、测量、转介或报告。GET /encounters/{id} 可恢复进度，GET /encounters/{id}/report 在未完成时返回 409。POST /observations 也会触发再评估。
6. GET /children/{id} 导出全部归属记录，PUT 或 DELETE /children/{id} 修改或级联删除。records 下支持 conditions、allergies、vaccinations、medications、attachments、reminders。POST /parse 接收不超过 2 MB 的 PDF、PNG 或 JPEG 文件字节，不接收访客文件。只保存确认后的摘要。

## 硬件边界

GET /devices 提供能力。默认模拟仪 sim-01、学龄仪 sim-junior 和模拟试剂 sim-ivd。温度、心率、呼吸、血氧、收缩压、舒张压分别使用 temperature / °C、heart_rate / bpm、respiratory_rate / 次/分钟、spo2 / %、systolic 与 diastolic / mmHg。数值必须是 JSON number。quality 支持 valid、invalid、unknown。断线可用 metadata.connection 为 offline 模拟。未连接及重复事件返回 409，类型、单位、时间、适龄不满足返回 422。

抗原通道为甲流、乙流、RSV、新冠。类型为定性，结果为阳性、阴性、无效、未测或未检测。引导模拟须使用 request.metadata 的 kit、sample、age、ifu 原值。手工转录使用 source 和 device_id 均为 manual，必须填写上述四项。转录值不代表试剂通过审核。

外接适配器在 [backend/adapter.py](../backend/adapter.py)。接入方需实现 capabilities、online() 及 verify(observation, proof)，在可信本机进程启动时调用 bridges.register(instance)。没有网络注册端点。自有协议网关负责把数据映射为统一 JSON，source 为 device，标识使用 hw- 前缀，外部证明单独传 X-Device-Proof。后端再检查身份、能力、状态、年龄、质量和事件唯一性。桥接实例只存在于进程内，默认无实例。测试适配器只在测试内生效，不能替代协议、签名设计、校准或实物联调。

## 配置和审计

GET /knowledge?q=RSV&months=36 返回检索条目、来源统计、检测注册表及工具 Schema。GET、PUT、DELETE /model 负责会话状态、配置与清除。POST /model/probe 使用合成咳嗽输入。配置必须提供临时 X-Model-Session，网页每次加载生成随机 UUID。仅允许预置提供商 HTTPS 地址，不跟随跳转。网页关闭时尽力清除，后端空闲 30 分钟失效。无密钥时可用本机模型。
