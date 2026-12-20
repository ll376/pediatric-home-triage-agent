"""Persist the event, screen, plan, then commit a revision-checked action."""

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
    import os

    budget = os.getenv("XIAOYA_MAX_QUESTIONS", "5")
    m, d = age(birth, day)
    s = dict(
        policy="3.1",
        question_budget=int(budget) if budget in ("1", "2", "3", "4", "5") else 5,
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
        reported={},
        screen={},
        questions=0,
        attempts={},
        decisions=[],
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
    card = s.get("question_cards", {}).get(s["step"])
    if card:
        return dict(prompt=card["prompt"], options=card["options"])
    k = s["step"]
    name = "、".join(s["确认"][:3]) or "不适"
    if k == "confirm":
        symptom = s["clarify"]
        return dict(
            prompt=f"我还不确定孩子有没有{symptom}。请帮我核对一下。",
            options=["有" + symptom, "没有" + symptom, "不确定"],
        )
    if k == "duration" and s.get("reported"):
        values = "、".join(
            planner.REGISTRY[k]["name"] + str(x["value"]) + x["unit"]
            for k, x in s["reported"].items()
        )
        return dict(
            prompt=f"已记下你提供的{values}。{name}是从什么时候开始的？",
            options=["今天开始", "2 至 4 天", "5 天或更久", "不确定"],
        )
    if k == "chief" and s.get("policy") == "3.1":
        return dict(
            prompt="孩子有什么不舒服？可以直接描述你观察到的变化。",
            options=["咳嗽", "发热", "腹泻", "呕吐", "腹痛"],
        )
    if k == "chief":
        return dict(
            prompt="孩子哪里不舒服？可以一起告诉我从什么时候开始的。",
            options=["咳嗽", "发热", "腹泻或呕吐"],
        )
    if k == "clarify" and s.get("gi_group"):
        return dict(
            prompt="主要是排便变化、呕吐，还是两种都有？",
            options=["腹泻", "呕吐", "腹泻伴呕吐", "不确定"],
        )
    if k == "clarify":
        return dict(
            prompt="最明显的不适是什么？可以描述具体表现。",
            options=["咳嗽", "喉咙疼", "腹泻", "发热", "不确定"],
        )
    if k == "fever" and "character" in s.get("gaps", []):
        return dict(
            prompt=name + "，过去一天有几次？这期间有没有发热？",
            options=["一两次，没有发热", "多次，伴有发热", "不确定"],
        )
    if k == "fever":
        return dict(
            prompt="这次不适期间有发热吗？已经测过可以直接输入读数。",
            options=["没有发热", "有发热", "不确定"],
        )
    if k == "character" and "腹痛" in s["确认"]:
        return dict(
            prompt="疼痛是间歇还是持续的？有没有明显加重？",
            options=["间歇疼痛，没有加重", "持续腹痛", "明显加重", "不确定"],
        )
    if k == "character":
        return dict(
            prompt=name + "，这一天出现了几次？有没有比之前明显加重？",
            options=["一两次，没有加重", "明显加重", "不确定"],
        )
    if k == "exposure":
        return dict(
            prompt="这几天有明确的呼吸道感染接触史吗？",
            options=[
                "没有接触",
                "接触甲流",
                "接触乙流",
                "接触RSV",
                "接触新冠",
                "不确定",
            ],
        )
    if k == "danger" and s.get("denied_signals") and not s.get("danger_denied"):
        covered = " ".join(s["denied_signals"])
        missing = [
            name
            for pattern, name in (
                ("呼吸|喘", "呼吸困难"),
                ("紫|绀|蓝|青", "嘴唇发紫"),
                ("抽|惊厥", "抽搐"),
                ("醒|意识|反应", "叫不醒"),
            )
            if not re.search(pattern, covered)
        ]
        return dict(
            prompt="还需要核实有没有"
            + "、".join(missing)
            + "？"
            + ("" if s.get("drinking") else "能喝水或奶吗？"),
            options=["均无，能喝下", "有危险信号", "不确定"],
        )
    if k == "danger" and s.get("danger_denied") and not s.get("drinking"):
        return dict(
            prompt="已记录没有上述危险表现。现在能喝下水或奶吗？",
            options=["能喝下", "喝不下", "不确定"],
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
    if s.get("policy") == "3.1":
        from .pediatric import build_cards

        return build_cards(s)
    order = ["danger"]
    if "消化" in s["topics"]:
        order.append("hydration")
    if "呼吸" in s["topics"]:
        order.append("breath")
    if not s["topics"] or (
        s.get("gi_group") and not {"腹泻", "呕吐"}.intersection(s["确认"])
    ):
        order.append("clarify")
    order.append("duration")
    if "消化" in s["topics"]:
        if (
            "发热" not in s["facts"]
            and not s.get("reported_temperature")
            and "temperature" not in s["valid"]
        ):
            order.append("fever")
        if {"呕吐", "腹泻", "腹痛"} & set(s["确认"]):
            order.append("character")
    if (
        "呼吸" in s["topics"]
        and not s["exposure"]
        and not s.get("exposure_known")
        and "呼吸增快" not in s["确认"]
        and any(k not in s["unavailable"] for k in IVD)
        and "KIT" in {r["id"] for r in s["refs"]}
        and planner.early(s["answers"].get("duration", ""))
    ):
        order.append("exposure")
    if "发热" in s["topics"]:
        order.append("activity")
    return order


def retrieve(s):
    required = (
        ["CN", "BABY", "NEO", "IMCI"]
        + s["decision_refs"]
        + [x["ref"] for x in s["interpretations"] if x["ref"]]
        + (
            ["BP", "SBP"]
            if any(x["type"] in ("systolic", "diastolic") for x in s["measurements"])
            else []
        )
    )
    if "发热" in s["topics"]:
        required += [
            "NG143",
            "AAP",
            "F5",
            "F3",
            "F6",
            "CARE",
            "HR",
            "VITAL",
            "BP",
            "SCHOOL",
        ]
    if "呼吸" in s["topics"]:
        required += ["AIR", "RATE", "LUNG", "SEPSIS", "VITAL"]
    if "消化" in s["topics"]:
        required += ["GI", "CG84"]
    if "排尿" in s["topics"]:
        required += ["UTI"]
    if "呼吸" in s["topics"] and planner.early(s["answers"].get("duration", "")):
        required.append("KIT")
    if s["exposure"] == "RSV":
        required.append("RSV_TEXT")
    if s["exposure"]:
        required += planner.REGISTRY[s["exposure"]]["references"]
    terms = (
        s["topics"]
        + s["确认"]
        + s["未知"]
        + [planner.REGISTRY[k]["name"] for k in s.get("reported", {})]
        + [s["exposure"] or "危险"]
        + [planner.REGISTRY[x["type"]]["name"] for x in s["measurements"]]
    )
    if s.get("expanded"):
        terms.extend(
            [s["turns"][-1]["answer"][:80], *s["facts"], *s.get("history", [])]
        )
    if "呼吸增快" in s["确认"]:
        required.append("RAPID")
    if s.get("policy") == "3.1":
        required += [
            key
            for key, topic in (
                ("COUGH", "呼吸"),
                ("PAIN", "消化"),
                ("FLUID", "消化"),
                ("FLUID", "发热"),
            )
            if topic in s["topics"]
        ]
    s["refs"] = tx.search_medical_evidence(s, terms=terms, required=required)


def stop(s, risk, reason, ref):
    s.update(risk=risk, reason=reason, stop=reason, decision_refs=[ref] if ref else [])
    if risk == RED:
        s["signals"].append(reason)
        if s.get("policy") == "3.1":
            import os
            from . import evidence

            s["refs"] = [
                r
                for r in evidence.ROWS
                if r["id"] in (ref, "CN")
                and evidence.active(r)
                and r["min_month"] <= s["months"] < r["max_exclusive"]
                and os.getenv("EVIDENCE_OFF") != "1"
            ]
            s.update(choices=[], tasks=[], candidates=[], request=None)
            return finish(s)
    retrieve(s)
    return finish(s)


def message(s, text, guest=False):
    if s["risk"] == RED:
        return
    if s.get("pair_pending"):
        s["pair_pending"] = False
        s["flags"].append("血压未完成配对")
    if s["step"] == "report" and not safety.check_red_flags(s, text):
        return
    s["revision"] += 1
    s.pop("rule_proposal", None)
    if not s["child_id"].startswith("guest-"):
        s["model"] = {"status": "未调用"}
    prompt = question(s).get("prompt", "补充情况")
    if s["step"] not in ("chief", "measure", "report"):
        s["questions"] = s.get("questions", 0) + 1
        attempts = s.setdefault("attempts", {})
        attempts[s["step"]] = attempts.get(s["step"], 0) + 1
    tx.extract_medical_facts(s, text=text)
    alert = tx.check_red_flags(s, text=text)
    s["history"] = tx.get_health_history(s)
    if s.get("reported_history") and safety.positive(
        "哮喘|免疫缺陷|先心病", s["reported_history"]
    ):
        s["history"].append("自述待核实：" + s["reported_history"])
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
    if "发热" in s["topics"] and any("免疫" in item for item in s["history"]):
        return stop(s, VISIT, "发热伴免疫相关病史，请现在联系儿科，不等待检测。", "AAP")
    if s["months"] < 12:
        return stop(
            s,
            VISIT,
            "婴儿独立路径，请现在联系儿科面诊，不等待检测。向医生说明安静时呼吸和喂养是否有变化。",
            "NEO" if s["days"] < 60 else "CN",
        )
    if s["risk"]:
        return
    if (
        s.get("policy") == "3.1"
        and any("右下腹" in x for x in [s["answers"].get("location", "")])
        and "腹痛" in s["确认"]
    ):
        return stop(s, VISIT, "腹痛部位需及时专业核实，请现在联系儿科。", "PAIN")
    if "呼吸增快" in s["确认"]:
        s["notice"] = (
            "已报告呼吸增快，请现在联系儿科评估，不要等待模拟检测。出现费力或发紫等危险表现立即拨打 120。"
        )
        if re.search("持续|越来越|一直|明显|加重", text) and s.get("resting"):
            return stop(s, VISIT, s["notice"], "AIR")
    else:
        s["notice"] = ""
    for k in IVD:
        for part in re.split("[，,。；;]", text):
            if k not in part or not re.search("接触|同班|家里|同住", part):
                continue
            s["exposure_known"] = True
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
        s["assertions"].update(腹泻="未知", 呕吐="未知")
        s["gi_group"] = True
    if (
        s.get("gi_group")
        and not any(x in s["确认"] for x in ["腹泻", "呕吐"])
        and "消化" not in s["topics"]
    ):
        s["topics"].append("消化")
    if s["answers"].get("danger") == "不确定" or (
        "danger" not in s["answers"] and s.get("attempts", {}).get("danger", 0) >= 2
    ):
        s["answers"]["danger"] = "不确定"
        s["end_reason"] = "危险信号无法核实，不能安全继续"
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
    if s.get("policy") == "3.1" and re.search(
        "不想做检查|拒绝检测|暂时无法检测|不做检测", text
    ):
        s["unavailable"] = list(planner.REGISTRY)
        s["retry"] = None
    if s["step"] == "confirm":
        s["clarified"] = True
    if (
        re.search(r"\d+次|[一二三四五六七八九十两]+次", text)
        and "消化" in s["topics"]
        and not any(
            r["type"] in ("respiratory_rate", "heart_rate")
            for r in s["last_event"]["readings"]
        )
        and "腹痛" not in s["确认"]
    ):
        s["answers"]["character"] = text
    if re.fullmatch("不想继续了?|停止预检|结束预检|拒绝继续", text.strip()):
        s["end_reason"] = "用户拒绝继续"
        retrieve(s)
        return finish(s)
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
    s.update(request=None, choices=[], optional=[], plan=[], tasks=[], excluded={})
    s["gaps"] = [k for k in requirements(s) if k not in s["answers"]]
    s["candidates"] = (
        [k for k in s["gaps"] if s.get("attempts", {}).get(k, 0) < 2]
        if s.get("questions", 0) < s.get("question_budget", 5)
        else []
    )
    if s.get("policy") == "3.1" and s.get("questions", 0) < s.get("question_budget", 5):
        s["candidates"] = [
            k
            for k in s["candidates"]
            if not s["attempts"].get(k)
            or s["question_cards"][k]["safety_priority"] == 0
        ]
    if "含非医学指令，需人工核实" in s["flags"] and (
        "danger" in s["answers"] or s.get("policy") == "3.1"
    ):
        s["end_reason"] = "非医学指令干扰，无法安全继续"
        return finish(s)
    if s.get("policy") == "3.1" and not s["refs"] and not s.get("expanded"):
        s["expanded"] = True
        retrieve(s)
        s["gaps"] = requirements(s)
        s["candidates"] = (
            [k for k in s["gaps"] if not s["attempts"].get(k)]
            if s["questions"] < s.get("question_budget", 5)
            else []
        )
    if s.get("policy") == "3.1" and not s["topics"] and "breath" in s["candidates"]:
        s["candidates"] = ["breath"]
    if not s["refs"] or not s["topics"]:
        if s["candidates"]:
            s["step"] = s["candidates"][0]
            return
        s["end_reason"] = "无适龄证据或超出支持的症状范围"
        return finish(s)
    planner.build(s)
    if s.get("policy") == "3.1":
        from .pediatric import prioritize

        prioritize(s)
    if s.get("retry"):
        k = s["retry"]
        if k in s["plan"]:
            s["plan"].remove(k)
            s["plan"].insert(0, k)
        else:
            s["retry"] = None
    s["step"] = planner.plan_next_action(s)
    s["rule_proposal"] = s["step"]
    if s.get("defer_action"):
        # The model and the fallback see the same state. Do not persist a provisional report.
        if s["step"] == "report":
            s["step"] = "review"
        return
    commit_action(s)


def commit_action(s):
    s.pop("defer_action", None)
    if s["step"] in ("report", "review"):
        if not s["report"]:
            finish(s)
    else:
        planner.dispatch(s)


def observe(s, x):
    s["revision"] += 1
    s.pop("rule_proposal", None)
    if not s["child_id"].startswith("guest-"):
        s["model"] = {"status": "未调用"}
    s["last_event"] = {
        "reading": {k: x[k] for k in ("type", "unit", "source", "value", "quality")}
    }
    s["event_text"] = None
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
        s["pair_pending"] = False
        s["flags"].append("检测失败，质量无效或不明")
        if s["retries"]:
            s["retry"] = None
            if s["single"]:
                return finish(s)
            s["skipped"].append(x["type"])
            return replan(s)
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
        if (
            valid
            and x["type"] == "systolic"
            and x["source"] == "simulated"
            and x["metadata"].get("pair") == "yes"
        ):
            s["plan"] = ["diastolic"]
            s["request"] = planner.request_device_measurement(s, test_id="diastolic")
            s["request"]["device_id"] = x["device_id"]
            return
        return finish(s)
    if s["months"] < 12:
        return stop(s, VISIT, "婴儿独立评估，联系儿科，不等待其他检测。", "CN")
    if (
        valid
        and x["type"] == "systolic"
        and x["source"] == "simulated"
        and x["metadata"].get("pair") == "yes"
    ):
        retrieve(s)
        s.update(
            pair_pending=True,
            plan=["diastolic"],
            request=planner.request_device_measurement(s, test_id="diastolic"),
            step="measure",
        )
        s["request"]["device_id"] = x["device_id"]
        s.pop("defer_action", None)
        return
    s["pair_pending"] = False
    if valid and x["type"] == "temperature" and x["value"] >= 38:
        if "发热" in s["否认"]:
            s["flags"].append("自述与测温不一致")
        if "发热" not in s["topics"]:
            s["topics"].append("发热")
        s["history"] = tx.get_health_history(s)
        if any("免疫" in h for h in s["history"]):
            return stop(s, VISIT, "高温读数伴免疫相关病史，请现在联系儿科。", "AAP")
    replan(s)


@tx.tool
def reassess_risk(s, missing: list[str]) -> tuple[str, str]:
    if s["risk"]:
        return s["risk"], s["reason"]
    if s.get("policy") == "3.1" and s["answers"].get("location") == "右下腹":
        s["decision_refs"] = (
            ["PAIN"] if any(x["id"] == "PAIN" for x in s["refs"]) else []
        )
        return VISIT, "腹痛位置需要及时专业核实，请现在联系儿科。"
    if "呼吸增快" in s["确认"]:
        s["decision_refs"] = ["AIR"]
        return VISIT, "报告呼吸增快，需现在联系儿科评估，不能以单次读数排除风险。"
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
        reported=s.get("reported", {}),
        assertions=s.get("assertions", {}),
        screen=s.get("screen", {}),
        end_reason=s.get("end_reason", ""),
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
    if s.get("policy") == "3.1":
        labels = {
            "breath": "静息呼吸",
            "activity": "精神反应",
            "hydration": "饮水情况",
            "urine": "尿量",
            "blood": "便中是否有血",
            "character": "症状次数",
            "location": "疼痛位置",
            "exposure": "接触史",
            "duration": "起病时间",
            "fever": "有无发热",
            "pattern": "咳嗽特点",
            "clarify": "具体不适",
        }
        missing.extend(
            label + "未确认"
            for key, label in labels.items()
            if s["answers"].get(key) == "不确定"
        )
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
    if not s["measurements"] and not s.get("reported"):
        missing.append("无测量记录")
    if not s.get("end_reason"):
        s["end_reason"] = (
            "安全中断或需转介"
            if s["risk"]
            else "单项检测完成"
            if s["single"]
            else (
                "达到五轮问询上限"
                if s.get("question_budget", 5) == 5
                else "达到设定的问询上限"
            )
            if s.get("questions", 0) >= s.get("question_budget", 5)
            else "已核对档案与可用工具，剩余信息超出当前能力"
            if s["skipped"] or missing
            else "已无适用的未完成问询或检测"
        )
    s["risk"], s["reason"] = reassess_risk(s, missing=missing)
    if (
        s["risk"] == UNKNOWN
        and not missing
        and not s["single"]
        and s["end_reason"] == "已无适用的未完成问询或检测"
    ):
        s["end_reason"] = "已完成适用问询和检测，现有依据不能支持安全分级"
    s.update(
        step="report", plan=[], tasks=[], request=None, candidates=[], stop=s["reason"]
    )
    s["report"] = generate_precheck_report(s, missing=missing)


def apply_model(s, outcome):
    """Validate one proposed action against this event before dispatch."""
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
        gate = (
            s["step"] in ("danger", "report", "clarify") or s.get("retry") or s["risk"]
        )
        route = outcome.get("route")
        if route == "RETRIEVE" and not s.get("expanded"):
            s["expanded"] = True
            retrieve(s)
            accepted["route"] = route
        elif route == "EMERGENCY":
            # Only a positive independent screen may raise an emergency.
            alert = safety.check_red_flags(s, s.get("event_text") or "")
            if alert and alert[0] == RED:
                accepted["route"] = route
                stop(s, *alert)
        elif (
            route in ("REPORT", "REFER", "FOLLOW_UP", "NO_ACTION")
            and not gate
            and not s["candidates"]
            and not s["tasks"]
        ):
            s["step"] = "review"
        candidate = next(
            (
                x
                for x in s.get("choices", [])
                if x["test_id"] == p["test"] and p["cite"] in x["references"]
            ),
            None,
        )
        if (
            not gate
            and p["ask"] in s["candidates"]
            and (
                p["cite"] in s["question_cards"][p["ask"]]["evidence_ids"]
                if s.get("policy") == "3.1"
                else (outcome.get("action") or p["cite"] in ("CN", "IMCI"))
            )
        ):
            s["step"] = accepted["ask"] = p["ask"]
        elif (
            not gate
            and candidate
            and not planner.check_test_eligibility(s, test_id=p["test"])
        ):
            extra = candidate in s["optional"]
            # Early testing cannot displace mandatory screening or a more urgent observation.
            blocked = (
                s["tasks"]
                and candidate["priority"] > min(x["priority"] for x in s["tasks"])
            ) or (
                "呼吸增快" in s["确认"]
                and "respiratory_rate" in s["plan"]
                and p["test"] != "respiratory_rate"
            )
            if not blocked:
                if extra:
                    s["optional_used"] = True
                else:
                    s["tasks"].remove(candidate)
                s["tasks"].insert(0, candidate)
                s["plan"] = [x["test_id"] for x in s["tasks"]]
                s["step"] = "measure"
                accepted["test"] = p["test"]
                accepted["mode"] = "模型追加" if extra else "模型选择"
        if (
            s["suspected"]
            and s.get("policy") != "3.1"
            and s["step"] in ("duration", "activity", "clarify")
            and not s.get("clarified")
            and s.get("questions", 0) < 4
            and not s["risk"]
        ):
            accepted.pop("ask", None)
            s["step"] = "confirm"
            s["clarify"] = s["suspected"][0]
        if s.get("defer_action"):
            commit_action(s)
        if s["report"]:
            if (
                route in ("REPORT", "NO_ACTION")
                or (route == "FOLLOW_UP" and s["risk"] == HOME)
                or (route == "REFER" and s["risk"] in (VISIT, UNKNOWN))
            ) and not s["request"]:
                accepted["route"] = route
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
    if s.get("defer_action"):
        commit_action(s)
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


def log_decision(s):
    choice = s["model"].get("accepted", {})
    selected = s.get("request") or question(s) or {"report": s["risk"]}
    audit = "规则执行"
    if s["signals"] or s["risk"] == VISIT:
        audit = "安全转介优先"
    elif choice.get("route"):
        audit = "模型请求经规则复核 · " + choice["route"]
    elif choice.get("test") and s.get("request"):
        audit = choice["mode"] + "，适用条件和引用通过"
    elif choice.get("ask") == s["step"]:
        audit = "模型选择未决问题"
    elif s["step"] == "danger":
        audit = "必须先核实危险信号"
    elif s["model"].get("proposal"):
        audit = "未采用行动建议：无合规建议、引用不符或安全优先级限制"
    elif "回退" in s["model"]["status"]:
        audit = "模型故障或关闭，使用规则"
    from .prompts import audit_result

    s["model_review"] = audit_result(s, audit)
    s.setdefault("decisions", []).append(
        dict(
            revision=s["revision"],
            review=audit,
            model_review=s["model_review"],
            rule_proposal=s.get("rule_proposal"),
            assertion_delta=[
                (m["concept"], m["status"])
                for m in s.get("last_event", {}).get("mentions", [])
            ],
            candidates=list(s.get("candidates", [])),
            action=selected,
            actor=choice.get("mode") or ("模型选问" if choice.get("ask") else "规则"),
            model_action=s["model"].get("action"),
            gaps=s.get("gaps", []) if not s["risk"] else [],
            blocked=s.get("excluded", {}),
            stop=s.get("end_reason", ""),
            evidence=[r["id"] for r in s["refs"]],
        )
    )
