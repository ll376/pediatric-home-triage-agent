# 本机 API 与硬件契约

[OpenAPI JSON](http://127.0.0.1:8765/openapi.json) 与 [Swagger UI](http://127.0.0.1:8765/docs)。只支持本机单用户研究环境。X-Child-ID 用于限定查询范围，访客还必须提供 X-Guest-Token。这些字段不能替代多用户认证。本地程序能访问档案列表，请勿用于真实个人信息。

以下 PowerShell 片段会写入一个合成档案、一次单项检测和一份报告。操作时间按中国标准时间校验。

```powershell
$base='http://127.0.0.1:8765/api/v1'
function Send-DemoJson($path,$payload,$headers=@{}) {
  $body=[Text.Encoding]::UTF8.GetBytes(($payload|ConvertTo-Json -Depth 6))
  Invoke-RestMethod "$base/$path" -Method Post -Headers $headers -ContentType 'application/json' -Body $body
}
$p=Send-DemoJson children @{nickname='示例';birth='2023-03-01';synthetic=$true}
$h=@{'X-Child-ID'=$p.id}
$e=Send-DemoJson encounters @{single=$true} $h
Invoke-RestMethod "$base/devices"
Send-DemoJson observations @{
 observation_id=[guid]::NewGuid().ToString()
 child_id=$p.id
 encounter_id=$e.id
 device_id='sim-01'
 type='temperature'
 value=38.1
 unit='°C'
 measured_at=[DateTimeOffset]::Now.ToString('o')
 source='simulated'
 quality='valid'
 method='软件模拟'
 metadata=@{}
} $h
Invoke-RestMethod "$base/encounters/$($e.id)/report" -Headers $h
$case=Send-DemoJson encounters @{single=$false} $h
Send-DemoJson "encounters/$($case.id)/messages" @{text='呼吸困难'} $h
```

| 相对路径 | 方法及用途 |
|---|---|
| /children，/children/{cid} | 列表、新建，详情与 JSON 导出、修改、级联删除 |
| /records/{kind}，/records/{kind}/{rid} | POST 新增，PUT 更新，DELETE 删除。记录包含 text、带时区的 at。 |
| /guests | POST 生成内存会话，DELETE 立即撤销 |
| /encounters，/encounters/{id} | POST 开始，GET 查询。轮询可取得异步模型结果。 |
| /encounters/{id}/messages，/finish，/report | POST 文本，POST 跳过待测项，GET 已完成报告。具体路径参见 OpenAPI。 |
| /devices，/observations | GET 设备清单，POST 统一事件 |
| /parse | POST 原始二进制，限普通档案。最多 2 MB，PDF 不超过 4 页。只返回候选值或图像格式与尺寸。 |
| /evidence，/public-health，/status | 适龄证据目录、过期全国书目、服务状态 |

数值类型 temperature、heart_rate、spo2、respiratory_rate、systolic、diastolic 分别配 °C、bpm、%、次/分钟、mmHg、mmHg。血压拆两条事件，可用 metadata 中相同的配对标识。质量 valid、invalid 或 unknown。source 为 simulated、manual 或 device。手动设备号为 manual。试剂 type 为新冠、甲流、乙流或 RSV，unit 为定性，value 为阳性、阴性、无效或未测。metadata 需包含 kit、sample、age、ifu。提交时间显示为测量时间，补录历史数据未开放。

设备方应先协商协议、设备身份校验、时钟同步、适龄范围和质量枚举，再实现将读数规范化为上述事件的适配器并登记设备。当前 device 路径默认返回 409；不能将真实测量伪装成模拟来源。相同 observation_id 重复、设备断线或错误阶段返回 409。身份不匹配返回 404。单位、年龄、时间等错误返回 422。没有持久化的断线补发队列。
