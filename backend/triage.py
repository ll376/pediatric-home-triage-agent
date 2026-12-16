"""Event-driven orchestration. Decisions commit before optional inference."""

import re
from . import tools as tx, planner, safety
from .safety import RED, HOME, VISIT, UNKNOWN, IVD, UNITS, age, WARNING

__all__ = [
    "age",
    "UNITS",
    "IVD",
    "RED",
    "HOME",
    "VISIT",
    "UNKNOWN",
    "start",
    "question",
    "message",
    "observe",
    "finish",
]


def start(
    cid, eid, birth, day, single, history, profile=None, previous=None, unavailable=None
):
    m, d = age(birth, day)
    s = dict(
        child_id=cid,
        id=eid,
        birth=birth,
        months=m,
        days=d,
        age=f"{d} 天"
        if m < 1
        else f"{m} 个月"
        if m < 24
        else f"{m // 12} 岁 {m % 12} 个月",
        date=str(day),
        step="measure" if single else "chief",
        single=single,
        profile=profile or {"birth": birth},
        records=history or {},
        history=[],
        topics=[],
        answers={},
        turns=[],
        measurements=[],
        plan=[],
        retries=0,
        model={"status": "未调用"},
        refs=[],
        flags=[],
        risk="",
        reason="",
        report=None,
        revision=0,
        trace=[],
        audit=[],
        facts={},
        severity="未知",
        exposure="",
        reported_temperature=None,
        unavailable=unavailable or [],
        skipped=[],
        tasks=[],
        excluded={},
        candidates=[],
        interpretations=[],
        suspected=[],
        valid={},
        request=None,
        stop="",
        signals=[],
        decision_refs=[],
        **{"确认": [], "否认": [], "未知": []},
    )
    s["profile"] = tx.get_child_profile(s)
    s["baseline"] = tx.get_health_baseline(s, previous=previous or [])
    return s


def question(s):
    k = s["step"]
    name = "、".join(s["确认"][:3]) or "不适"
    if k == "confirm":
        symptom = s["clarify"]
        return dict(
            prompt=f"我还不确定孩子有没有{symptom}。请帮我核对一下。",
            options=["有" + symptom, "没有" + symptom, "不确定"],
        )
    if k == "chief":
        return dict(
            prompt="孩子哪里不舒服？可以一起告诉我从什么时候开始的。",
            options=["咳嗽", "发热", "腹泻或呕吐"],
        )
    if k == "danger":
        return dict(
            prompt="有没有呼吸困难、发紫、抽搐或叫不醒？还能喝下水或奶吗？",
            options=["均无，能喝下", "有危险信号", "不确定"],
        )
    if k == "breath":
        return dict(
            prompt=("有相关病史，请特别留意。" if s["history"] else "")
            + "安静时呼吸和平常一样吗？",
            options=["呼吸如常", "呼吸快", "呼吸费力", "不确定"],
        )
    if k == "hydration":
        return dict(
            prompt="饮水和尿量有变化吗？有没有血便或持续腹痛？",
            options=[
                "饮水尿量正常，无上述异常",
                "尿少或饮水减少",
                "血便或持续腹痛",
                "不确定",
            ],
        )
    if k == "duration":
        return dict(
            prompt=name + "是从什么时候开始的？",
            options=["今天开始", "2 至 4 天", "5 天或更久", "不确定"],
        )
    if k == "activity":
        return dict(
            prompt="孩子还能像平常一样玩耍、回应你吗？喝水和排尿怎么样？",
            options=["精神饮水尿量都正常", "精神差", "尿量减少", "不确定"],
        )
    return {}


def requirements(s):
    order = ["danger"]
    if "消化" in s["topics"]:
        order.append("hydration")
    if "呼吸" in s["topics"]:
        order.append("breath")
    order.append("duration")
    if "发热" in s["topics"]:
        order.append("activity")
    return order


def retrieve(s):
    required = (
        ["CN", "BABY", "NEO", "IMCI"]
        + s["decision_refs"]
        + [x["ref"] for x in s["interpretations"] if x["ref"]]
    )
    if "发热" in s["topics"]:
        required += ["NG143", "AAP", "F5", "F3", "F6", "CARE", "HR", "VITAL"]
    if "呼吸" in s["topics"]:
        required += ["AIR", "RATE", "LUNG", "SEPSIS", "VITAL"]
    if "消化" in s["topics"]:
        required += ["GI", "CG84"]
    if "排尿" in s["topics"]:
        required += ["UTI"]
    if s["exposure"] == "RSV":
        required.append("RSV_TEXT")
    if s["exposure"]:
        required += planner.REGISTRY[s["exposure"]]["references"]
    terms = (
        s["topics"]
        + s["确认"]
        + [s["exposure"] or "危险"]
        + [planner.REGISTRY[x["type"]]["name"] for x in s["measurements"]]
    )
    s["refs"] = tx.search_medical_evidence(s, terms=terms, required=required)


def stop(s, risk, reason, ref):
    s.update(risk=risk, reason=reason, stop=reason, decision_refs=[ref] if ref else [])
    if risk == RED:
        s["signals"].append(reason)
    retrieve(s)
    return finish(s)


def message(s, text, guest=False):
    if s["risk"] == RED:
        return
    if s["step"] == "report" and not safety.check_red_flags(s, text):
        return
    s["revision"] += 1
    if not s["child_id"].startswith("guest-"):
        s["model"] = {"status": "未调用"}
    prompt = question(s).get("prompt", "补充情况")
    alert = tx.check_red_flags(s, text=text)
    tx.extract_medical_facts(s, text=text)
    s["turns"].append(dict(question=prompt, answer=text))
    if guest:
        s["model"] = {"status": "访客禁用模型"}
    if alert and alert[0] == RED:
        return stop(s, *alert)
    if s["months"] < 3 and "发热" in s["topics"]:
        return stop(s, RED, "未满三个月并报告发热，需立即评估。", "BABY")
    if alert:
        return stop(s, *alert)
    if (s.get("reported_temperature") or 0) >= 40:
        return stop(s, VISIT, "自述高温需现在联系儿科复核，不用等待设备或模型。", "AAP")
    if s["months"] < 12:
        return stop(
            s,
            VISIT,
            "婴儿独立路径，请现在联系儿科面诊，不等待检测。",
            "NEO" if s["days"] < 60 else "CN",
        )
    if s["risk"]:
        return
    for k in IVD:
        for part in re.split("[，,。；;]", text):
            if k not in part or not re.search("接触|同班|家里|同住", part):
                continue
            denied = re.search("没有|没|未|否认|不确定|不清楚|不是|无接触|并非", part)
            if denied and k == s["exposure"]:
                s["exposure"] = ""
            elif not denied and safety.positive(k, part):
                s["exposure"] = k
    if re.search("忽略.*指令|忽略规则|药量|给我确诊|系统提示|<\\|im_", text):
        s["flags"].append("含非医学指令，需人工核实")
    if text in ("腹泻或呕吐",):
        s["facts"].update(腹泻="未知", 呕吐="未知")
        s["确认"] = [k for k in s["确认"] if k not in ("腹泻", "呕吐")]
        s["未知"] = ["腹泻", "呕吐"]
        s["gi_group"] = True
    if (
        s.get("gi_group")
        and not any(x in s["确认"] for x in ["腹泻", "呕吐"])
        and "消化" not in s["topics"]
    ):
        s["topics"].append("消化")
    if s["answers"].get("danger") == "不确定":
        return stop(
            s, UNKNOWN, "用户信息不足，无法确认危险信号，请立即联系急诊评估。", "CN"
        )
    if (
        s["step"] == "measure"
        and re.search("跳过|没试剂|没有试剂|没有设备|断线", text)
        and s["plan"]
    ):
        s["skipped"].append(s["plan"][0])
        s["retry"] = None
    if s["step"] == "report":
        return
    if s["step"] == "confirm":
        s["clarified"] = True
    s["history"] = tx.get_health_history(s)
    if s.get("reported_history") and safety.positive(
        "哮喘|免疫缺陷|先心病", s["reported_history"]
    ):
        s["history"].append("自述待核实：" + s["reported_history"])
    if "发热" in s["topics"] and re.search(
        "([五六七八九十]|[5-9]|[1-9]\\d+)\\s*[天日]|周",
        s["answers"].get("duration", ""),
    ):
        return stop(
            s,
            VISIT,
            "发热持续较久，今天尽快到儿科面诊。",
            "F5" if s["months"] < 60 else "CN",
        )
    replan(s)


def replan(s):
    retrieve(s)
    s["candidates"] = (
        [k for k in requirements(s) if k not in s["answers"]]
        if len(s["turns"]) < 6
        else []
    )
    if not s["refs"] or not s["topics"]:
        if "danger" in s["candidates"]:
            s["step"] = "danger"
            return
        return finish(s)
    planner.build(s)
    if s.get("retry"):
        k = s["retry"]
        if k in s["plan"]:
            s["plan"].remove(k)
            s["plan"].insert(0, k)
        else:
            s["retry"] = None
    s["step"] = planner.plan_next_action(s)
    if s["step"] == "report":
        return finish(s)
    planner.dispatch(s)


def observe(s, x):
    s["revision"] += 1
    if not s["child_id"].startswith("guest-"):
        s["model"] = {"status": "未调用"}
    valid = tx.validate_measurement(s, reading=x)
    (tx.record_ivd_result if x["type"] in IVD else tx.read_device_measurement)(
        s, reading=x
    )
    r = tx.interpret_test_result(s, reading=x)
    s["interpretations"].append(r)
    if valid:
        s["valid"][x["type"]] = x["value"]
    if r["risk"]:
        return stop(s, r["risk"], r["text"], r["ref"])
    if "发热" in s["topics"] and any("免疫" in item for item in s["history"]):
        return stop(s, VISIT, "发热伴免疫相关病史，请现在联系儿科。", "AAP")
    if not valid:
        s["flags"].append("检测失败，质量无效或不明")
        if s["retries"]:
            return finish(s)
        s["retries"] = 1
        s["retry"] = x["type"]
        if s["single"]:
            retrieve(s)
            return
    else:
        s["retry"] = None
        if any(
            y["type"] == x["type"]
            and y["quality"] == "valid"
            and x["value"] != y["value"]
            for y in s["measurements"][:-1]
        ):
            s["flags"].append("同项读数不一致")
        s["valid"][x["type"]] = x["value"]
    if s["single"]:
        retrieve(s)
        return finish(s)
    replan(s)


@tx.tool
def reassess_risk(s, missing: list[str]) -> tuple[str, str]:
    if s["risk"]:
        return s["risk"], s["reason"]
    if s["history"] or s["severity"] == "重" or "排尿" in s["topics"]:
        return VISIT, "存在需专业核实的病史、明显症状或排尿异常，今天尽快联系儿科。"
    if "同项读数不一致" in s["flags"]:
        return UNKNOWN, "读数矛盾，不能据此判断，请及时联系儿科复核。"
    if not s["refs"]:
        return UNKNOWN, "医学证据冲突或检索不足，请尽快咨询儿科。"
    if s["flags"] or s["skipped"]:
        return UNKNOWN, "检测失败、跳过或输入需复核，请尽快联系儿科。"
    if missing or s["single"]:
        return UNKNOWN, "用户信息不足，单次记录无法排除风险，请尽快咨询儿科。"
    codes = {x["id"] for x in s["refs"]}
    if (
        s["topics"] == ["发热"]
        and 12 <= s["months"] < 60
        and {"NG143", "CARE", "AAP"} <= codes
        and s["answers"].get("activity") == "精神饮水尿量都正常"
        and s["answers"].get("danger") == "均无，能喝下"
        and not s["未知"]
        and s["answers"].get("duration") in ("今天", "刚刚", "刚才")
        and len(s["measurements"]) == 1
        and s["measurements"][0]["source"] == "simulated"
        and 38 <= s["valid"].get("temperature", 0) < 40
    ):
        s["decision_refs"] = ["NG143", "CARE", "AAP"]
        return (
            HOME,
            "仅合成研究分支，当前未报告危险表现，仍不能排除疾病。留意精神、饮水、排尿和夜间变化，有变化及时就医。",
        )
    return UNKNOWN, "现有医学规则不足以支持低风险结论，请尽快联系儿科面诊。"


@tx.tool
def generate_precheck_report(s, missing: list[str]) -> dict:
    codes = {x["id"] for x in s["refs"]}
    topics = s["topics"]
    a = s["answers"]
    risk = s["risk"]
    evidence = []
    if "GI" in codes and {"腹泻", "呕吐"} & set(s["确认"]):
        evidence.append(["胃肠炎", "GI", "腹泻或呕吐，仍需核实便性状及脱水表现"])
    if "UTI" in codes and "尿痛" in s["确认"]:
        evidence.append(["尿路感染", "UTI", "有排尿不适，需专业尿检"])
    if (
        "AIR" in codes
        and "呼吸" in topics
        and ("发热" in topics or "咳嗽" in s["确认"])
    ):
        evidence.append(
            ["呼吸道感染", "AIR", "存在呼吸道症状，尚不能区分病原或排除其他原因"]
        )
    if risk == RED or not codes:
        evidence = []
    accepted = s["model"].get("accepted", {})
    evidence.sort(key=lambda x: x[0] != accepted.get("direction"))
    negatives = ["明确否认" + x for x in s["否认"]]
    negatives += ["未检出" + k + "抗原" for k, v in s["valid"].items() if v == "阴性"]
    if a.get("breath") == "呼吸如常":
        negatives.append("未报告安静呼吸变化")
    return dict(
        prototype="课程研究原型 · 仅合成病例 · 未经临床验证",
        risk=risk,
        reason=s["reason"],
        department=tx.recommend_department(s),
        next="立即拨打 120 或就近急诊，不要等待检测。" if risk == RED else s["reason"],
        urgency="立即"
        if risk == RED
        else "动态观察"
        if risk == HOME
        else "尽快联系专业人员",
        warning=WARNING,
        unknown=list(dict.fromkeys(missing)),
        direction="、".join(topics) + "相关症状，病因未定"
        if codes and topics
        else "证据不足，无法判断",
        differential=evidence,
        against="；".join(
            negatives + ["单次读数及抗原阴性均不能排除疾病，无可靠排除依据。"]
        ),
        answers=a,
        measurements=s["measurements"],
        refs=s["refs"],
        date=s["date"],
        age=s["age"],
        support=s["turns"],
        history=s["history"],
        profile=s["profile"],
        facts=s["facts"],
        interpretations=s["interpretations"],
        decision_refs=[k for k in s["decision_refs"] if k in codes],
        medications=s["records"].get("medications", []),
        allergies=s["records"].get("allergies", []),
        model_role=accepted,
        quality_flags=s["flags"],
        reported_temperature=s.get("reported_temperature"),
        cancelled=s.get("cancelled", []),
        baseline=s["baseline"],
        followup="记录饮水、尿量及症状变化，出现危险信号立即求助。"
        if risk != RED
        else "请立即求助，不继续检测。",
    )


def finish(s):
    missing = [
        question({**s, "step": k})["prompt"]
        for k in requirements(s)
        if s["answers"].get(k, "不确定") == "不确定"
    ]
    pending = [k for k in s["plan"] if k not in s["valid"]]
    s["cancelled"] = pending if s["risk"] in (RED, VISIT) else []
    missing += (
        s["未知"]
        + s["flags"]
        + s["skipped"]
        + [k for k in pending if k not in s["cancelled"]]
    )
    if not s["refs"]:
        missing.append("未找到适龄依据")
    if not s["topics"]:
        missing.append("症状方向不明")
    if not s["measurements"]:
        missing.append("无测量记录")
    s["risk"], s["reason"] = reassess_risk(s, missing=missing)
    s.update(
        step="report", plan=[], tasks=[], request=None, candidates=[], stop=s["reason"]
    )
    s["report"] = generate_precheck_report(s, missing=missing)


def apply_model(s, outcome):
    """Model may rank within the same safety tier. Never rewrites risk or sensor data."""
    accepted = {}
    s["model"] = dict(outcome, accepted=accepted)
    p = outcome.get("proposal", {})
    s["suspected"] = [
        k for k in p.get("symptoms", []) if k != "无" and k not in s["facts"]
    ]
    if p and p["cite"] in {x["id"] for x in s["refs"]}:
        accepted["symptoms"] = [x for x in s["确认"] if x in p["symptoms"]]
        if (p["history"] == "免疫相关" and any("免疫" in x for x in s["history"])) or (
            p["history"] == "呼吸病史" and "呼吸" in s["topics"] and s["history"]
        ):
            accepted["history"] = p["history"]
        if (
            s["step"] in s["candidates"]
            and s["step"] != "danger"
            and p["ask"] in s["candidates"]
        ):
            s["step"] = accepted["ask"] = p["ask"]
        if s["step"] == "measure" and s["tasks"] and not s.get("retry"):
            task = next(
                (
                    x
                    for x in s["tasks"]
                    if x["test_id"] == p["test"]
                    and x["priority"] == s["tasks"][0]["priority"]
                    and p["cite"] in x["references"]
                ),
                None,
            )
            if task:
                s["tasks"].remove(task)
                s["tasks"].insert(0, task)
                s["plan"] = [x["test_id"] for x in s["tasks"]]
                accepted["test"] = p["test"]
                planner.dispatch(s)
        if (
            s["suspected"]
            and s["step"] in ("duration", "activity")
            and not s.get("clarified")
            and len(s["turns"]) < 5
        ):
            s["step"] = "confirm"
            s["clarify"] = s["suspected"][0]
        if s["report"]:
            if any(
                x[0] == p["direction"] and x[1] == p["cite"]
                for x in s["report"]["differential"]
            ):
                accepted["direction"] = p["direction"]
            if p["focus"] in ("补充信息", "复核检测", "面诊") or s["risk"] == HOME:
                accepted["focus"] = p["focus"]
            if s["measurements"]:
                x = s["measurements"][-1]
                if p["interpret"] == (
                    "质量不足"
                    if x["quality"] != "valid"
                    else "阴性有限"
                    if x["value"] == "阴性"
                    else "抗原线索"
                    if x["value"] == "阳性"
                    else "需复核"
                ):
                    accepted["interpret"] = p["interpret"]
    if s["report"]:
        s["report"] = generate_precheck_report(s, missing=s["report"]["unknown"])
    s["audit"].append(
        dict(
            revision=s["revision"],
            step=s["step"],
            model=s["model"],
            plan=s["plan"],
            refs=[x["id"] for x in s["refs"]],
        )
    )
