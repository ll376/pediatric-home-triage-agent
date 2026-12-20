"""Information needs for synthetic research. Language bands are not clinical cutoffs."""

import re

SIGNALS = dict(
    breathing="呼吸|喘|胸|憋|气促|窒息",
    color="绀|紫|青|蓝",
    seizure="抽|惊厥",
    responsive="意识|醒|反应|昏|嗜睡|晕",
    intake="喝|吞|奶|进食|饮|吐|进水",
)
STATES = {"否认": "ABSENT", "未知": "UNCERTAIN", "确认": "PRESENT"}


def update(s, event):
    signals = s.setdefault("safety_state", {k: dict(status="UNKNOWN") for k in SIGNALS})
    v = event["active"]
    seen = {}
    for x in event["background"] + event["mentions"]:
        if x["concept"] != "危险":
            continue
        key = next(
            (k for k, p in SIGNALS.items() if re.search(p, x["span"])), x["span"]
        )
        scope = x.get("scope", "current")
        status = STATES[x["status"]]
        if scope != "current":
            if (
                scope != "history"
                or not event["resolved"]
                or signals.get(key, {}).get("status") == "PRESENT"
            ):
                continue
            status = "RESOLVED"
        if key in seen and seen[key] != status and not event["corrected"]:
            status = "CONFLICTED"
        seen[key] = status
        row = dict(
            status=status,
            scope=scope,
            subject="child",
            source="caregiver",
            span=x["span"],
            turn=s["revision"],
            at=s["date"],
        )
        signals[key] = row
        s.setdefault("signal_history", []).append(dict(row, key=key))
    if s.get("policy") != "3.1":
        return
    a = s["answers"]
    if re.search("不会说话|说不清楚|不能表达|还不会说", v):
        s["expression"] = "observer"
    if re.search("呼吸", v) and re.search("不清楚|算不算|不确定|不知道", v):
        s["breath_unknown"] = True
    if re.search("呼吸如常|呼吸正常|呼吸平稳", v):
        s["breath_unknown"] = False
    # A normal descriptor must be asserted in its own clause.
    certain = "，".join(
        part
        for part in re.split("[,，。；;]", v)
        if not re.search(
            "不清楚|算不算|不确定|不知道|说不准|是否|有没有|正常吗|能不能|不正常|不如常",
            part,
        )
    )
    if re.search(
        "精神(?:状态)?(?:很|还|挺|都)?(?:不错|好|正常|如常)|照常玩|活动如常", certain
    ):
        a["activity"] = "精神如常"
    if re.search(
        "能喝|可以喝|喝得下|喝水[^，]*正常|饮水[^，]*正常|喝得少|喝得比平时少", certain
    ) and not re.search("不知道|不确定|能不能", v):
        a["hydration"] = "喝得少" if "少" in v.split("尿")[0] else "能喝水"
    if re.search("尿量[^，]*正常|排尿如常|小便正常|尿量和平时一样", certain):
        a["urine"] = "尿量如常"
    for key, pattern in dict(
        location="肚脐|上腹|下腹|左边|右边|整片|整个肚子|肚子中间",
        pattern="干咳|有痰|湿咳|夜间更明显|运动后更明显",
        blood="血便|便血|便中带血|大便不带血",
        character="水样便|稀便",
        exposure="没有相关接触|没有接触",
    ).items():
        if re.search(pattern, v) and not re.search("不知道|不确定", v):
            a[key] = v[:50]
    if re.search("没发烧|没有发烧|没有发热|体温正常", v) or s.get(
        "reported_temperature"
    ):
        a["fever"] = "已有描述"
    if re.search("变好|好转|减轻|越来越|没有变化|变重", v):
        a["trend"] = v[:40]
    for code in ("新冠", "甲流", "乙流", "RSV"):
        if re.search(code + ".{0,6}(?:阴性|阳性)", v):
            s.setdefault("prior_ivd", {})[code] = dict(
                source="caregiver", verified=False
            )


def build_cards(s):
    a = s["answers"]
    m = s["months"]
    limits = " ".join(s.get("records", {}).get("conditions", []))
    observer = (
        m < 36
        or s.get("expression") == "observer"
        or bool(re.search("语言障碍|表达困难|不会说话|不能表达", limits))
    )
    band = (
        "新生儿"
        if s["days"] < 28
        else "小月龄"
        if m < 3
        else "婴儿"
        if m < 12
        else "幼儿"
        if m < 36
        else "学龄前"
        if m < 72
        else "学龄期"
    )
    s["context"] = dict(
        stage=band,
        years=m // 12,
        observer=observer,
        months=m,
        days=s["days"],
        history=bool(s["history"]),
        episode_id=s["id"],
    )
    known = set(s["确认"])
    refs = {r["id"] for r in s["refs"]}
    cards = {}

    def need(key, importance, refs_for, purpose, prompt, options):
        condition = {
            "PAIN": "腹痛" in known,
            "COUGH": "咳嗽" in known,
            "GI": "消化" in s["topics"],
            "CG84": bool(known & {"腹泻", "呕吐"}),
            "NG143": "发热" in s["topics"],
            "F5": "发热" in s["topics"],
            "UTI": "排尿" in s["topics"],
            "AIR": "呼吸" in s["topics"] or s.get("breath_unknown"),
        }
        ids = [x for x in refs_for.split() if x in refs and condition.get(x, True)]
        if key in a or not ids:
            return
        n = s["attempts"].get(key, 0)
        gain = (
            "核实当前安全性",
            "改变转介或检测条件",
            "补全本次症状",
            "核实可选检测线索",
        )[importance]
        if n:
            prompt = "还没确认这项情况。" + prompt + "不清楚可以选“不确定”。"
        cards[key] = dict(
            question_id=key,
            clinical_concept=key,
            purpose=purpose,
            applicable_age=band,
            related_symptoms=sorted(known),
            required_facts=list(s["topics"]),
            excluded_facts=[key],
            evidence_ids=ids,
            safety_priority=importance,
            expected_information_gain=gain,
            possible_next_actions=["复核安全", "补充信息", "评估检测", "转介"],
            already_answered=False,
            attempt_count=n,
            question_type="观察" if observer else "描述",
            answer_schema="单项或文字",
            prompt=prompt,
            options=options + ["不确定"] + ([] if importance < 2 else ["跳过问题"]),
        )

    if s["single"] or s["risk"]:
        s["question_cards"] = {}
        return []
    resp = "呼吸" in s["topics"]
    gi = "消化" in s["topics"]
    fever = "发热" in s["topics"]
    topic = "、".join(s["确认"][:2]) or "不舒服"
    if (
        resp
        or s.get("breath_unknown")
        or "呼吸增快" in s.get("未知", [])
        or fever
        and m < 60
    ):
        intro = "孩子有相关病史。" if s["history"] else ""
        need(
            "breath",
            0,
            "AIR COUGH NG143 CN",
            "先确认静息呼吸变化，决定是否停止常规流程",
            intro
            + (
                "观察孩子安静时的胸腹起伏，呼吸和平时相比怎么样？"
                if observer
                else "孩子安静休息时，呼吸和平时相比怎么样？"
            ),
            ["呼吸如常", "安静时呼吸加快", "呼吸费力"],
        )
    if "腹痛" in known:
        need(
            "location",
            0,
            "PAIN GI",
            "核对疼痛部位和变化，决定是否需要面诊",
            "孩子会护着肚子的哪个位置？" if observer else "孩子能指出肚子哪里最疼吗？",
            ["肚脐周围", "右下腹", "整个肚子"],
        )
    if gi or fever:
        need(
            "hydration",
            0 if gi else 1,
            "FLUID CG84 NG143 CN",
            "判断摄入是否受限",
            "孩子现在喝东西怎么样？" if observer else "孩子现在喝水怎么样？",
            ["能喝水", "喝得比平时少", "喝不下水"],
        )
    if gi:
        need(
            "urine",
            1,
            "FLUID CG84",
            "了解液体丢失后的排尿变化",
            "和往常相比，孩子的尿量怎么样？",
            ["尿量正常", "尿量减少", "无尿"],
        )
        if "腹泻" in known:
            need(
                "blood",
                1,
                "CN GI CG84",
                "核对需要面诊的排便异常",
                "这次大便里有没有血？",
                ["没有血便", "有血便"],
            )
        if known & {"腹泻", "呕吐"}:
            symptom = "腹泻" if "腹泻" in known else "呕吐"
            need(
                "character",
                2,
                "GI CG84 FLUID",
                "了解近期液体丢失次数",
                f"这次{symptom}大约有多少次？",
                ["1次", "2次", "3次"],
            )
    if not s["topics"] or s.get("gi_group") and not known:
        need(
            "clarify",
            1,
            "CN IMCI",
            "明确主诉以选择评估方向",
            "现在最想了解孩子的哪种不适？",
            ["咳嗽", "发热", "腹痛", "腹泻", "呕吐"],
        )
    if s["topics"]:
        if fever or resp or gi:
            need(
                "activity",
                0 if fever else 2,
                "CN NG143 PAIN",
                "区分日常活动和反应变化",
                "孩子现在对你的逗引反应怎么样？"
                if observer
                else "孩子现在的精神状态和平常比怎么样？",
                ["精神正常", "精神差", "叫不醒"],
            )
        need(
            "duration",
            1 if fever else 2,
            "COUGH PAIN GI F5 UTI AIR CN",
            "了解起病时间，核对证据和检测窗口",
            topic + "最早是什么时候开始的？",
            ["今天开始", "昨天开始", "两天", "5天或更久"],
        )
        if (
            "发热" not in s["facts"]
            and "temperature" not in s["valid"]
            and not s.get("reported_temperature")
        ):
            need(
                "fever",
                2,
                "CN NG143 GI",
                "了解是否伴随发热",
                "这次不舒服时，有没有发热？",
                ["没有发热", "有发热"],
            )
        if "咳嗽" in known:
            need(
                "pattern",
                2,
                "COUGH",
                "了解咳嗽性质和诱因",
                "听起来更像哪种咳嗽？" if observer else "孩子咳嗽有什么特点？",
                ["干咳", "有痰", "夜间更明显", "运动后更明显"],
            )
        if (
            resp
            and "呼吸增快" not in known
            and not s.get("exposure")
            and not s.get("exposure_known")
            and "KIT" in refs
            and not set(("甲流", "乙流", "新冠", "RSV")).issubset(set(s["unavailable"]))
            and not s.get("prior_ivd")
            and not set(s["valid"]) & {"甲流", "乙流", "新冠", "RSV"}
        ):
            need(
                "exposure",
                3,
                "KIT",
                "仅评估模拟检测是否有额外价值",
                "最近有明确的呼吸道感染接触史吗？",
                ["没有相关接触", "接触甲流", "接触乙流", "接触新冠", "接触RSV"],
            )
    s["question_cards"] = dict(
        sorted(
            cards.items(),
            key=lambda pair: (
                pair[1]["safety_priority"],
                pair[1]["attempt_count"],
            ),
        )
    )
    return list(s["question_cards"])


def prioritize(s):
    cards = s["question_cards"]
    pending = s["candidates"]
    unresolved = [k for k in s["gaps"] if cards[k]["safety_priority"] == 0]
    if unresolved:
        s["candidates"] = [k for k in pending if k in unresolved]
    if unresolved or any(
        s["answers"].get(k) == "不确定"
        for k in ("breath", "hydration", "activity", "location")
    ):
        for x in s["choices"]:
            s["excluded"][x["test_id"]] = "需先核实安全相关信息"
        s.update(choices=[], tasks=[], plan=[], optional=[], retry=None)
    elif s["exposure"] in s["plan"] and not any(
        cards[k]["safety_priority"] < 2 for k in pending
    ):
        s["plan"].sort(
            key=lambda k: k != s["exposure"] and k not in ("respiratory_rate", "spo2")
        )
