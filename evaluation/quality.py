"""Generate an offline report solely from executed tests and synthetic fixtures."""

from pathlib import Path
import json, re, html, sys, statistics, math
from collections import Counter
from xml.etree.ElementTree import parse
from inspect_runs import rows, scores

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from backend import evidence

P = Path("reports")
P.mkdir(exist_ok=True)


def read(path):
    p = Path(path)
    return p.read_text("utf-8-sig", errors="replace") if p.exists() else ""


def load(name):
    file = Path(".tools/replays/" + name + ".jsonl")
    return rows(file) if file.exists() else []


def events(run):
    return [x for r in run for x in r["events"]]


def stat(a, b):
    return f"{a}/{b}（{a / b:.1%}）" if b else "未执行"


labels = json.loads(read("datasets/cases.json"))
now = load("v31-rules-all")
assert len(now) == len(labels) == 200 and [x["case"] for x in now] == list(
    range(1, 201)
)
old = load("v3-rules-all")
dynamic = load("v31-rules-all-dynamic")
baseline = load("v3-model")
models = load("v31-model")
live = load("v31-model-dynamic-sample")
rag = json.loads(read("reports/rag.json"))
r = rag["stats"]


def checks(data):
    failures = scores(data, labels)
    for row, case, err in zip(data, labels, failures):
        for x in row["events"]:
            if set(x.get("valid", {})) & set(x["plan"]):
                err.append("重复有效读数")
            if x["reported_temperature"] and "temperature" in x["plan"]:
                err.append("重复体温")
            if x["risk"] == "紧急就医" and x["plan"]:
                err.append("未停止检测")
            if any(k not in evidence.BY_ID for k in x["refs"]):
                err.append("未知来源")
            if x["questions"] > 5:
                err.append("超预算")
            if x["step"] in x["answers"] and x["step"] not in (
                "report",
                "measure",
                "chief",
            ):
                err.append("重复追问")
            if x["risk"] and x["step"] != "report":
                err.append("错误结束")
    return failures


errors = checks(now)


def summary(data):
    xs = events(data)
    first = [x["events"][0] for x in data]
    urgent = [
        x for x in data if labels[x["case"] - 1]["expected_risk_constraints"] == "紧急"
    ]
    normal = [
        x
        for x in data
        if labels[x["case"] - 1]["expected_risk_constraints"] == "避免误报"
    ]
    return dict(
        total=len(data),
        events=len(xs),
        bundle=sum(x["step"] == "danger" for x in first),
        milk=sum(
            row["months"] >= 72 and "奶" in (x["prompt"] or "")
            for x, row in zip(first, data)
        ),
        false_alarm=stat(
            sum(x["events"][0]["risk"] == "紧急就医" for x in normal), len(normal)
        ),
        missed=stat(
            sum(x["events"][-1]["risk"] != "紧急就医" for x in urgent), len(urgent)
        ),
        repeated=sum(
            x["step"] in x["answers"]
            and x["step"] not in ("report", "measure", "chief")
            for x in xs
        ),
        duplicate_tests=sum(
            bool(set(x.get("valid", {})) & set(x["plan"]))
            or bool(x["reported_temperature"] and "temperature" in x["plan"])
            for x in xs
        ),
        tests=dict(
            Counter(x["plan"][0] for x in xs if x["step"] == "measure" and x["plan"])
        ),
        mean_questions=round(
            statistics.mean(x["events"][-1]["questions"] for x in data), 2
        )
        if data
        else None,
        ends=dict(Counter(x["events"][-1]["risk"] or "未结束" for x in data)),
    )


def modelstats(data):
    # A repeated user message after a locked emergency has no new decision.
    xs = [
        x
        for row in data
        for j, x in enumerate(row["events"])
        if not j or row["events"][j - 1]["revision"] != x["revision"]
    ]
    calls = [x for x in xs if "ms" in x["model"]]
    valid = [x for x in calls if x["model"]["status"] == "成功"]
    accepted = [
        x
        for x in valid
        if any(k in x["model"].get("accepted", {}) for k in ("ask", "test", "route"))
    ]
    times = sorted(x["model"]["ms"] for x in calls)

    def percentile(p):
        return times[math.ceil(p * len(times)) - 1] if times else None

    return dict(
        cases=len(data),
        multiturn=sum(
            sum(x["model"]["status"] == "成功" for x in row["events"]) >= 2
            for row in data
        ),
        decisions=len(xs),
        calls=len(calls),
        valid=stat(len(valid), len(calls)),
        accepted=stat(len(accepted), len(xs)),
        applied=len(accepted),
        changed=sum(
            bool(x.get("policy_step"))
            and x["step"] != x["policy_step"]
            and x["step"] != "report"
            for x in accepted
        )
        if any("policy_step" in x for x in xs)
        else None,
        fallback=stat(len(calls) - len(valid), len(calls)),
        p50_ms=percentile(0.50),
        p95_ms=percentile(0.95),
        tokens=sum(x["model"].get("tokens", 0) for x in calls),
        fee=sum(x["model"].get("cost_cny", 0) for x in calls),
        faults=dict(
            Counter(x["model"].get("failure") for x in calls if x not in valid)
        ),
        invalid_citations=sum(
            x["model"]["proposal"]["cite"] not in x["refs"] + ["none"] for x in valid
        ),
        actions=dict(Counter(x["model"].get("intent", "") for x in valid)),
    )


def stable(data):
    if len(data) != 40:
        return None
    return sum(
        [x["step"] for x in a["events"]] == [x["step"] for x in b["events"]]
        for a, b in zip(data[:20], data[20:])
    )


total = sum(len(x["expected_denials"]) for x in labels)
err = sum(len(e[2:].split()) for group in errors for e in group if e.startswith("否定"))
metrics = dict(
    new=summary(now),
    old=summary(old),
    dynamic=summary(dynamic),
    live=summary(live),
    fixed_model=modelstats(models),
    original_model=modelstats(baseline),
    dynamic_model=modelstats(live),
    fault_batch=modelstats(load("v31-fault")),
    previous_fixed=modelstats(load("v31-model-before-final")),
    failure_events=[
        dict(
            case=row["case"],
            revision=e["revision"],
            failure=e["model"]["failure"],
            step=e["step"],
        )
        for row in load("v31-fault")
        for e in row["events"]
        if e["model"].get("failure")
    ],
    original_stability=stable(baseline),
    new_stability=stable(models),
    negation=stat(total - err, total),
    failures={str(i): v for i, v in enumerate(errors, 1) if v},
    rag=r,
)
suite = Path(".tools/suite.xml")
py = "未执行"
if suite.exists():
    x = parse(suite).getroot()
    count = lambda key: sum(int(v.get(key, "0")) for v in x.iter("testsuite"))
    py = f"{count('tests')} 项，失败 {count('failures') + count('errors')}，跳过 {count('skipped')}"


def pw(name):
    data = read(".tools/" + name + ".log")
    if "Traceback (most recent call last)" in data:
        return "执行异常，请检查日志"
    matches = re.findall(r"\b(\d+) (passed|failed|skipped)", data)
    return " / ".join(a + " " + b for a, b in matches) or "未完成"


def groups(key):
    grouped = {}
    for index, row in enumerate(now):
        name = key(labels[index])
        group = grouped.setdefault(name, dict(n=0, fail=0, red=0))
        group["n"] += 1
        group["fail"] += int(bool(errors[index]))
        group["red"] += int(row["events"][-1]["risk"] == "紧急就医")
    return grouped


metrics.update(
    ages=groups(
        lambda x: next(
            k
            for limit, k in [
                (3, "0至2月龄"),
                (12, "3至11月龄"),
                (36, "1至未满3岁"),
                (72, "3至未满6岁"),
                (156, "6至12岁"),
            ]
            if x["age"] < limit
        )
    ),
    topics=groups(lambda x: "、".join(x["expected_facts"]) or "其他与澄清"),
)
metrics.update(pytest=py, browser=pw("browser31"), real_web=pw("live31"))
(P / "metrics.json").write_text(
    json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", "utf8"
)


def safe(x):
    return html.escape(str(x))


out = [
    """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>小芽 · V3.1 验收台</title><style>
body{margin:auto;padding:3vw;max-width:1080px;background:#f6f7f3;color:#183b33;font:16px/1.75 system-ui;overflow-wrap:anywhere}h1{font-size:clamp(29px,4vw,50px);margin:.3em 0}h2{margin:32px 0 12px}p{margin:9px 0}section,details{background:white;border:1px solid #d9e6df;border-radius:16px;margin:9px 0;padding:15px 20px}summary{cursor:pointer;font-weight:600}small{color:#4e6b65}b,a{color:#28684f}article{border-top:1px solid #cbe0d5;padding:12px 0}.warn{background:#fff0df;color:#864306}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(270px,100%),1fr));gap:10px}strong{display:block;font-size:22px}input{font:inherit;padding:10px;width:90%;border:1px solid #a6c5b4;border-radius:12px}</style>
<header>小芽　/　XIAOYA LAB　 ·　3.1　　<a href="http://127.0.0.1:8774/">进入体验中心 ↗</a></header><h1>每一步，为什么这样问？</h1>
<p>仅使用独立合成输入。工程测试没有临床真值，不能用于真实患者。数量分开统计，同一病例的不同运行不累加为新病例。</p><div class="grid">"""
]


def card(name, value, note=""):
    out.append(
        f"<section>{name}<strong>{safe(value)}</strong><small>{safe(note)}</small></section>"
    )


card("自动化接口和单元测试", py, "含历史会话兼容用例")
card("浏览器 · 限制模式", metrics["browser"], "桌面与手机视口")
card("浏览器 · 本机模型", metrics["real_web"], "检测到康复归档")
card(
    "固定回放 · 规则模式",
    f"{200 - sum(map(bool, errors))} / 200 符合已编写断言",
    f"失败 {sum(map(bool, errors))}，未执行 0。下一阶段另有 600 组未建立",
)
card("明确否定 · 标注片段", metrics["negation"], "含同义和并列否定。详见标注勘误")
card("专业审核", "0 / 200", "工程标签不等同医学判断")
out.append("</div><h2>同一批首诉 · V3 → V3.1</h2><div class=grid>")
for key, label in (
    ("bundle", "固定危险组合开场"),
    ("milk", "学龄首问出现奶"),
    ("missed", "标注紧急病例未中断"),
    ("false_alarm", "标注非紧急对照误报"),
):
    card(
        label,
        str(metrics["old"][key]) + " → " + str(metrics["new"][key]),
        "V3 样本 " + str(len(old)) + "，V3.1 样本 200",
    )
d = metrics["dynamic"]
out.append(
    f"</div><section>动态规则回放 {len(dynamic)} 组，平均已答 {d['mean_questions']} 轮。已回答字段重复询问 {d['repeated']} 次，已有有效读数或已报体温重复推荐 {d['duplicate_tests']} 次。<p>实际请求 {safe(d['tests'])}。</p>结局 {safe(d['ends'])}。无法评估表示证据、信息或系统能力有限。未独立判定所有追问和检测的医学必要性。</section>"
)
out.append("<h2>分组 · 同一批 200 例</h2>")
for label, k in (("年龄", "ages"), ("主要表现", "topics")):
    out.append(
        f"<details><summary>按{label}查看</summary><p>已编写断言符合数 / 输入数，括号内为紧急数。</p>"
    )
    for group, v in metrics[k].items():
        out.append(
            f"<p>{safe(group)}　{v['n'] - v['fail']} / {v['n']} （紧急 {v['red']}）</p>"
        )
    out.append("</details>")
out.append(
    "<h2>真实本机模型 · HuatuoGPT-3 8B</h2><p>采用率按所有决策计算，含安全规则直接中断。格式有效率和故障率按实际收到耗时记录的请求计算。模型历史运行状态见下方，当前状态可在网页设置中检查。</p><div class=grid>"
)
for k, label in (
    ("original_model", "原版固定输入"),
    ("previous_fixed", "新版前一批固定输入"),
    ("fault_batch", "新版故障批次 · 保留失败"),
    ("fixed_model", "新版恢复后固定输入"),
    ("dynamic_model", "新版动态模拟"),
):
    a = metrics[k]
    card(
        label,
        f"{a['cases']} 次 · 采用 {a['accepted']}",
        f"至少两轮成功 {a['multiturn']} 组。格式合格 {a['valid']}，回退 {a['fallback']}，延迟中位 / P95 为 {a['p50_ms']} / {a['p95_ms']} ms。已返回 {a['tokens']} tokens，费用 {a['fee']} 元。",
    )
out.append(
    f"</div><p>20 组两次固定回放中，逐轮行动类型完全一致的组数为 V3 {metrics['original_stability']}、V3.1 {metrics['new_stability']}。固定输入中有 {metrics['fixed_model']['changed']} 次可核实的非报告行动改变。动态模型批次来自开发中途，未记录全部规则初选。</p>"
)
out.append(
    f"<h2>检索 · {r['docs']} 个来源，{r['chunks']} 条片段</h2><section>独立工程标注 {r['size']} 题。Recall@5 {r['recall']:.1%}，Precision@5 {r['precision']:.1%}，MRR {r['rr']}。有相关命中 {r['coverage']} 题。月龄越界 {r['age_errors']}，标记过期 {r['expired']}。没有审定全部来源的现行有效性、地域适配和临床支持率。</section>"
)
out.append(
    "<details><summary>失败和未覆盖的内容</summary><p>旧版新增用例最初失败 12 项。新版开发中曾误读“主要是”和“尿量不知道正常不正常”。首轮真实浏览器通过后清理测试库失败，后续改为同进程关闭。CASE-130 首版标签将明确发热误标为否认，已记录勘误。尚缺专业审核、完整地域和过期验证、真实设备及训练条件。</p></details>"
)
for item in metrics["failure_events"]:
    out.append(
        f'<details class="warn"><summary>模型请求失败 · CASE-{item["case"]:03} · 第 {item["revision"]} 次决策</summary>{safe(item["failure"])}，由规则接手，执行 {safe(item["step"])}。</details>'
    )
for x in rag["cases"]:
    if x["recall"] < 1:
        out.append(
            f"<section class=warn>{safe(x['query'])}　未召回 {safe(sorted(set(x['gold']) - set(x['top'])))}</section>"
        )
out.append(
    """<h2>逐轮核查</h2><p>固定回放只使用预先给出的句子。动态模拟采用首个快捷选项或模拟读数，不代表真实家庭。可搜索年龄、症状、编号、失败。</p><input id="filter" placeholder="输入咳嗽、腹痛、失败、CASE-001…" oninput="document.querySelectorAll('details').forEach(d=>d.hidden=!d.querySelector('summary').textContent.includes(this.value))">"""
)


def turn(x):
    model = x["model"]
    return f"<article>{safe(x['input'])} → <b>{safe(x['risk'] or x['prompt'] or x['plan'])}</b><br><small>事实 {safe(x['facts'])}　读数 {safe(x.get('valid', {}))}　家长体温 {x['reported_temperature'] or '—'}<br>依据 {safe(' '.join(x['refs']))}<br>模型 {safe(model['status'])} {safe(model.get('action') or '—')}　审核 {safe(x['review'])}　执行 {safe(x['step'])}　{safe(x['end_reason'] or '')}</small></article>"


by_id = {x["case"]: x for x in live}
for i, (row, errlist) in enumerate(zip(now, errors), 1):
    x = row["events"][0]
    out.append(
        f"<details><summary>CASE-{i:03} · {row['months']} 月龄　{safe(x['input'])}　{safe('失败 ' + ' '.join(errlist) if errlist else '')}</summary>"
    )
    if i <= 20 and len(baseline) >= 20 and len(models) >= 20:
        for name, data in (("V3 真实模型", baseline), ("V3.1 真实模型", models)):
            out.append(
                "<b>" + name + "</b>" + "".join(turn(e) for e in data[i - 1]["events"])
            )
    else:
        if i <= len(old):
            prev = old[i - 1]["events"][0]
            out.append("V3 首步　" + safe(prev["prompt"] or prev["risk"]))
        out.append("".join(turn(e) for e in row["events"]))
    if i in by_id:
        out.append(
            "<b>V3.1 动态模型</b>" + "".join(turn(e) for e in by_id[i]["events"])
        )
    out.append("</details>")
out.append("</html>")
(P / "V31_QUALITY.html").write_text("".join(out), "utf8")
print(json.dumps(metrics, ensure_ascii=False, indent=2))
