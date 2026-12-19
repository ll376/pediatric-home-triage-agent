"""Export synthetic fixtures only. Never read from the application database."""
from pathlib import Path
import json, statistics
from collections import Counter
from html import escape

def show(val):
    return escape(str(val))

def describe(obj):
    if isinstance(obj, dict):
        return " ".join(str(obj.get(k,"")) for k in ("type","value","unit","quality"))
    return str(obj)

def report():
    rows=[json.loads(Path(f".tools/v3-real/{i:02}.json").read_text("utf8")) for i in range(1,61)]
    assert [r["case"] for r in rows]==list(range(1,61))
    ev=[e for r in rows for e in r["events"]]
    ok=[e["model"] for e in ev if e["model"]["status"]=="成功"]
    assert ok and all(m["model"]=="huatuo3" for m in ok)
    stats=dict(events=len(ev),cases_with_model=sum(any(e["model"]["status"]=="成功" for e in r["events"]) for r in rows),
               status=Counter(e["model"]["status"] for e in ev),
               tokens=sum(m["tokens"] for m in ok),cost=sum(m["cost_cny"] for m in ok),
               median_ms=statistics.median(m["ms"] for m in ok),
               max_ms=max(m["ms"] for m in ok), risk=Counter(r["risk"] for r in rows),
               entry=Counter(r["entry"] for r in rows),tools=Counter(k for r in rows for k in r["tests"]),
               intent=Counter(m.get("intent") for m in ok),actor=Counter(e["action"]["actor"] for e in ev),
               review=Counter(e["review"] for e in ev).most_common(10),end=Counter(r["stop"] for r in rows).most_common(8))
    print(json.dumps(stats,ensure_ascii=False,indent=1))
    html=['''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>小芽 · 60 组问询回放</title>
<style>body{background:#f5f8f4;color:#203b32;font:16px/1.65 system-ui;margin:4% auto;width:min(95%,960px)}details{background:white;border-radius:14px;padding:15px;margin:9px 0}summary{cursor:pointer}article{border-top:1px solid #d5e2db;padding:16px 0;overflow-wrap:anywhere}small{color:#46625a}b{color:#256653}p{margin:5px 0}</style>
<h1>小芽 · 60 组问询回放</h1><p>合成病例 · 研究预览 · 仅供软件验收。展开查看每次输入和回写。模型候选须经审核，状态与风险均非临床结论。证据编号对应 backend/abstracts.txt。</p>''']
    html.append(f'<p>{len(ev)} 次决策，{len(ok)} 次有效模型响应。{show(dict(stats["risk"]))}</p>')
    for r in rows:
        html.append(f'<details><summary><b>{r["case"]:02}　{show(r["risk"])}</b> · {show(r["chief"])}<br><small>日龄 {r["days"]} · {"检测先行" if r["entry"]=="device" else "描述先行"} · {r["turns"]} 轮问询 · {show(" / ".join(r["tests"]) or "无设备回写")}</small></summary>')
        for i,e in enumerate(r["events"],1):
            m=e["model"]
            a=e["action"]
            facts="、".join(f'{x["name"]} {x["status"]} {describe(x.get("value",""))}（{x["source"]}）' for x in e["facts"])
            result=e["result"]
            text=result.get("prompt") or result.get("test_id") or result.get("report") or "已记入事件"
            html.append(f'<article><b>{i}　{show(describe(e["input"]))}</b><p>事实　{show(facts or "无新事实")}</p><small>检索　{show(" · ".join(e["refs"]) or "无")}</small><p>模型　{show(m["status"])} {show(m.get("action",""))} {show(m.get("ms",""))} ms</p><p>安全复核　{show(e["review"])}</p><p>执行　{show(a["action"])} · {show(a["reason"])} {show(" ".join(a["evidence"]))}</p><p>回写　{show(text)}</p></article>')
        html.append(f'<b>结束依据　{show(r["stop"])}</b></details>')
    Path("public/cases.html").write_text("\n".join(html)+"</html>\n","utf8")

if __name__=="__main__":
    report()
