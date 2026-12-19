"""Verify the recorded run, then render one portable, offline review document."""

import html
import gzip
import base64
import json
import statistics
from collections import Counter
from pathlib import Path

root = Path(".tools/acceptance-events")
cases = [json.loads((root / f"{i:02}.json").read_text("utf8")) for i in range(1, 37)]
events = [e for c in cases for e in c["events"]]
calls = [e["model"] for e in events if e["model"]["status"] == "成功"]
for i, c in enumerate(cases, 1):
    assert c["case"] == i and c["hardware"]["id"] == "huatuo3"
    seq = c["events"]
    assert len(seq) >= 2 and sum(e["model"]["status"] == "成功" for e in seq) >= 2
    assert c["questions"] <= 5 and c["stop"] and seq[-1]["review"]["stop"] == c["stop"]
    assert seq[-1]["action"] == "report" and all(
        e["action"] != "report" for e in seq[:-1]
    )
    for j, e in enumerate(seq, 1):
        review = e["review"]
        assert (
            review["revision"] == j
            and e["evidence_text"]
            and review["evidence"] == e["refs"]
        )
        m = e["model"]
        if m["status"] == "成功":
            assert m["model"] == "huatuo3" and m["cost_cny"] == 0
            assert m["action"] == "none" or m["action"] in m["menu"]
        if e["action"] == "measure":
            k = review["action"]["test_id"]
            assert k not in e["reported"] and k not in e["validated"]
        if e["risk"] == "紧急就医":
            assert m["status"] == "未调用" and j == len(seq)
        if review["actor"] != "规则":
            kind, item = m["action"].split("@")[0].split(":")
            assert item == (
                review["action"].get("test_id") if kind == "test" else e["action"]
            )
            assert m["action"].split("@")[1] in e["refs"]
stats = {
    "事件": len(events),
    "调用状态": Counter(e["model"]["status"] for e in events),
    "模型耗时中位毫秒": statistics.median(m["ms"] for m in calls),
    "模型耗时范围毫秒": [min(m["ms"] for m in calls), max(m["ms"] for m in calls)],
    "tokens": sum(m["tokens"] for m in calls),
    "费用": sum(m["cost_cny"] for m in calls),
    "决策": Counter(e["review"]["actor"] for e in events),
    "结局": Counter(c["risk"] for c in cases),
    "停止": Counter(c["stop"] for c in cases),
    "提交": Counter(e["input"]["type"] for e in events if isinstance(e["input"], dict)),
    "行动": Counter(e["action"] for e in events),
    "模型检测": Counter(
        m["accepted"]["test"] for m in calls if "test" in m["accepted"]
    ),
}
print(json.dumps(stats, ensure_ascii=False, indent=1))
print(
    "终点仍有缺项",
    [(c["case"], c["events"][-1]["gaps"]) for c in cases if c["events"][-1]["gaps"]],
)
print(
    "模型追加",
    [
        (c["case"], e["model"]["action"])
        for c in cases
        for e in c["events"]
        if e["review"]["actor"] == "模型追加"
    ],
)
print(
    "规则兜底",
    [
        (c["case"], e["action"])
        for c in cases
        for e in c["events"]
        if e["action"] not in ("report", "danger") and e["review"]["actor"] == "规则"
    ],
)
names = dict(
    temperature="体温",
    heart_rate="心率",
    spo2="血氧",
    respiratory_rate="呼吸频率",
    danger="核实危险信号",
    breath="呼吸情况",
    fever="是否发热",
    activity="精神与饮水",
    exposure="接触史",
    duration="病程",
    clarify="补充主诉",
    character="症状特点",
    hydration="饮水与排尿",
    confirm="核实症状",
    report="报告",
    measure="测量",
)


def label(k):
    return names.get(k, k)


def esc(x):
    return html.escape(str(x))


def action(e):
    return label(e["review"]["action"].get("test_id", e["action"]))


def row(k, v):
    return f"<dt>{esc(k)}</dt><dd>{esc(v)}</dd>"


def show(x):
    return json.dumps(x, ensure_ascii=False, indent=2)


page = [
    """<!doctype html><html lang="zh-CN"><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>小芽 · 合成病例审阅</title>
<style>
body{font:16px/1.72 system-ui,"Microsoft YaHei",sans-serif;color:#243e36;background:#f6f8f4;max-width:1060px;margin:auto;padding:26px 4vw}h1{font-size:clamp(26px,5vw,40px);margin:8px 0}header{border-left:6px solid #417965;padding-left:22px}b,dt{color:#316851;font-weight:650}summary{cursor:pointer;padding:14px 0}summary:hover{text-decoration:underline}.case{background:white;border:1px solid #dbe6df;border-radius:14px;margin:14px 0;padding:4px 20px}.case>summary{font-weight:600}small{display:block;color:#516861;font-weight:400;margin-top:4px}article{border-top:1px solid #dbe6df;padding:12px 0}dl{display:grid;grid-template-columns:6em 1fr;gap:5px}dd{margin:0;overflow-wrap:anywhere}pre{font-size:14px;white-space:pre-wrap;overflow-wrap:anywhere;background:#f7f9f4;padding:12px}.red{color:#ad3414}a{color:#21634f}nav{margin:18px 0}nav a{display:inline-block;margin:4px 12px 4px 0}h2{font-size:20px}h3{font-size:17px;margin:6px 0}@media(max-width:600px){dl{display:block}dt{margin-top:10px}.case{padding:2px 12px}}
</style><header id=top>小芽 XIAOYA · V2 专项验收<h1>一次问询是怎样做出决定的</h1>本地 HuatuoGPT-3-8B · Vulkan · 36 组合成病例 · 硬件为模拟。仅用于评审软件行为，未经临床验证。</header>"""
]
page.append(
    f"<p>共 {len(events)} 个事件，模型成功返回 {len(calls)} 次。模型选问 {stats['决策']['模型选问']} 次，选择检测 {stats['决策']['模型选择']} 次，追加检测 {stats['决策']['模型追加']} 次。点击病例逐轮查看。每轮末尾可展开完整结构化记录。</p>"
)
page.append(
    "<p>“未调用”可出现在安全中断时。none 表示模型未提议下一步，由规则接管。知识片段来自项目摘要，引用编号与 backend/abstracts.txt 对应。所有数字均来自软件运行记录。</p>"
)
page.append(
    "<details><summary>展开汇总统计</summary><pre>"
    + esc(show(stats))
    + "</pre></details>"
)
for c in cases:
    seq = c["events"]
    title = f"{c['case']:02}　{seq[0]['input']}"
    path = " → ".join(action(e) for e in seq)
    risk = c["risk"]
    color = "red" if risk == "紧急就医" else ""
    page.append(
        f'<details class=case id="c{c["case"]}"><summary>{esc(title)}　<span class="{color}">{esc(risk)}</span><small>{c["days"]} 日龄 · {c["questions"]} 轮追问　{esc(path)}</small></summary>'
    )
    for j, e in enumerate(seq, 1):
        m = e["model"]
        item = e["input"]
        value = (
            item
            if isinstance(item, str)
            else f"模拟 {label(item['type'])}　{item['value']} {item['unit']} · {item['quality']}"
        )
        facts = [k + " · " + v for k, v in e["facts"].items() if v != "未提及"]
        facts += [
            f"自述{label(k)} {v['value']}{v['unit']}（未核实）"
            for k, v in e["reported"].items()
        ]
        facts += [f"{label(k)} {v}" for k, v in e["validated"].items()]
        a = e["review"]["action"]
        display = a.get("prompt", action(e))
        if e["reason"]:
            display = e["risk"] + " · " + e["reason"]
        page.append(f"<article><h3>{j:02}　{esc(value)}</h3><dl>")
        page.extend(
            [
                row("累计事实", "，".join(facts) or "待核实"),
                row(
                    "未决项", "、".join(map(label, e["review"]["gaps"])) or "无或已中断"
                ),
                row("证据编号", " · ".join(e["refs"])),
                row(
                    "模型提议",
                    str(m.get("action") or m["status"])
                    + ("　" + str(m["ms"]) + " ms" if "ms" in m else ""),
                ),
                row("安全审核", e["review"]["review"]),
                row("实际动作", display),
                row("结束原因", e["review"]["stop"] or "继续获取信息"),
            ]
        )
        page.append(
            "</dl><details><summary>查看事实原文、证据摘要、可选行动、排除理由和工具记录</summary><pre>"
            + "正在读取本地记录…"
            + "</pre></details></article>"
        )
    page.append('<a href="#top">回到开头</a></details>')
# Keep the visible timeline static. Inflate only the detailed, repetitive evidence,
# and use textContent so no caregiver input can act as HTML.
packed = base64.b64encode(gzip.compress(show(cases).encode(), mtime=0)).decode()
page.append(
    """
<script type="application/octet-stream" id="log">"""
    + packed
    + """</script>
<script>
(async()=>{
  const nodes = document.querySelectorAll("article pre");
  try {
    const bytes=Uint8Array.from(atob(document.getElementById("log").textContent),c=>c.charCodeAt(0));
    const data=new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
    const json=await new Response(data).text();
    const events=JSON.parse(json).flatMap(c=>c.events);
    if(events.length!==nodes.length) throw Error();
    nodes.forEach((node,i)=>node.textContent=JSON.stringify(events[i],null,2));
    const a=document.createElement("a");
    a.href=URL.createObjectURL(new Blob([json],{type:"application/json"}));
    a.download="xiaoya-synthetic-events.json";
    a.textContent="导出 36 组完整合成记录（JSON）";
    document.querySelector("header").after(a);
  }catch{
    nodes.forEach(node=>node.textContent="请用新版 Edge 或 Chrome 打开此本地文件。");
  }
})();
</script></html>"""
)
Path("docs/DECISION_EVENTS.html").write_text("".join(page), encoding="utf8")
