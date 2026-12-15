import re
from datetime import date

from . import evidence

RED = "紧急就医"
VISIT = "建议就医"
UNKNOWN = "无法评估"
HOME = "居家观察"
WARNING = "若呼吸困难、口唇发紫、抽搐、叫不醒、无法喝水或喝什么都吐，立即拨打 120 或就近急诊。"
DANGER = r"失去知觉|没有意识|意识模糊|无法唤醒|呼吸时胸口凹陷|不省人事|无法进水|水也喝不下|无法吞咽|喘不上气|喘不过气|呼吸不顺|口周青紫|嘴巴变紫|抽筋|人事不省|昏睡不醒|意识丧失|不省人事|喝啥吐啥|水都喝不了|呼吸不了|停止呼吸|呼吸微弱|呼吸吃力|呼吸很快|呼吸困难|不能唤醒|叫不起来|呼吸(?:很|非常|特别)?(?:困难|费力|急促|暂停|停止|不畅)|喘(?:不[上过来]|憋|不过|不上)|气促|鼻扇|三凹征|胸[壁口].{0,4}凹陷|窒息|不呼吸|没[有了]?呼吸(?!困难|费力|急促|暂停|不畅)|发绀|紫绀|(?:嘴|唇|脸).{0,5}(?:紫|蓝|青)|抽搐|抽风|惊厥|意识(?:不清|障碍|模糊)|昏迷|叫不醒|唤不醒|无反应|没[有]?反应|嗜睡|昏厥|喝不[进下]|无法(?:喝|饮|进食|吃奶)|不能(?:喝|饮|吃奶)|拒奶|(?:喝|吃|喂).{0,6}(?:都吐|就吐|全吐)|呕血|吐血|呕吐绿色|颈部僵硬|按压不褪色|休克|失去意识"
PAT = {
    "呼吸": "咳|鼻涕|鼻塞|咽痛|喉咙|喘",
    "发热": "发热|发烧|高烧|低烧|高热|低热|烧到|烧了|体温升高",
    "消化": "呕吐|腹泻|拉肚子|腹痛|肚子疼|稀便|水样便|便血|血便|吐了",
}
CONCERN = "尿少|尿量减少|尿很少|无尿|没尿|精神差|精神不好|反应弱|血便|便血|持续腹痛|剧痛|频繁呕吐|皮疹|呼吸快|呼吸增快|吃奶减少|加重|脱水|哭闹不止"
QUESTIONS = {
    "chief": ("孩子哪里不舒服？", ["咳嗽", "发热", "腹泻或呕吐"]),
    "danger": (
        "有呼吸困难、发紫、抽搐或叫不醒吗？能喝下水或奶吗？",
        ["均无，能喝下", "有危险信号", "不确定"],
    ),
    "hydration": (
        "饮水和尿量如何？有血便或持续腹痛吗？",
        ["饮水尿量正常，无上述异常", "尿少或饮水减少", "血便或持续腹痛", "不确定"],
    ),
    "breath": (
        "安静时呼吸和平常一样吗？",
        ["呼吸如常", "呼吸快", "呼吸费力", "不确定"],
    ),
    "duration": ("症状持续了多久？", ["今天开始", "2 至 4 天", "5 天或更久", "不确定"]),
    "green": (
        "合成病例的 NICE NG143 表 2 是否已由专业人员完整核对？精神、饮水和排尿是否如常？",
        ["已核对，全绿且如常", "有异常", "未核对或不确定"],
    ),
}
UNITS = {
    "temperature": "°C",
    "spo2": "%",
    "heart_rate": "bpm",
    "respiratory_rate": "次/分钟",
    "systolic": "mmHg",
    "diastolic": "mmHg",
}
IVD = ["新冠", "甲流", "乙流", "RSV"]


def age(birth, day):
    b = date.fromisoformat(birth)
    m = (day.year - b.year) * 12 + day.month - b.month - (day.day < b.day)
    return m, (day - b).days


def question(s):
    return (
        dict(zip(("prompt", "options"), QUESTIONS[s["step"]]))
        if s["step"] in QUESTIONS
        else {}
    )


def start(cid, eid, birth, day, single, history):
    m, d = age(birth, day)
    return dict(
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
        history=history,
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
    )


def signal(s, reason, risk=RED):
    s["risk"] = risk
    s["reason"] = reason
    s["refs"] = evidence.search(["危险"] + s["topics"], s["months"])
    return finish(s)


def finish(s):
    s["step"] = "report"
    a = s["answers"]
    topics = s["topics"]
    missing = [
        QUESTIONS[k][0]
        for k in ["chief", "danger", "duration"]
        + (["hydration"] if "消化" in topics else [])
        + (["breath"] if "呼吸" in topics else [])
        + (["green"] if "发热" in topics else [])
        if k not in a or "不确定" in a[k]
    ]
    readings = s["measurements"]
    valid = {item["type"] for item in readings if item["quality"] == "valid"}
    missing.extend(t for t in s["plan"] if t not in valid)
    if not s["refs"]:
        missing.append("未找到适龄依据")
    if s["flags"]:
        missing.extend(s["flags"])
    codes = {d["id"] for d in s["refs"]}
    if not s["risk"]:
        s["risk"], s["reason"] = (
            UNKNOWN,
            "资料不足或超出已核实规则范围，请尽快联系儿科评估。",
        )
        if (
            s["flags"]
            or s["history"]
            or a.get("duration") == "5 天或更久"
            or a.get("green") == "有异常"
        ):
            s["risk"], s["reason"] = (
                VISIT,
                "有异常、病史或持续症状，建议今天尽快到儿科评估。",
            )
        elif (
            not missing
            and topics == ["发热"]
            and 12 <= s["months"] < 60
            and "NG143" in codes
            and a.get("green") == QUESTIONS["green"][1][0]
            and a.get("danger") == QUESTIONS["danger"][1][0]
            and valid == {"temperature"}
            and len(readings) == 1
            and a["chief"] in ("发热", "发烧")
            and readings[0]["source"] == "simulated"
            # Exact synthetic fixture only. This value is NOT a clinical boundary.
            and readings[0]["value"] == 38.1
            and a["duration"] == QUESTIONS["duration"][1][0]
        ):
            s["risk"], s["reason"] = (
                HOME,
                "仅演示已完整核对全绿的合成情形。居家观察不能排除疾病，变化时及时就医。",
            )
    if not readings:
        missing.append("无测量记录")
    if not topics:
        missing.append("症状方向不明")
    s["report"] = dict(
        prototype="课程研究原型 · 仅合成病例 · 未经临床验证",
        risk=s["risk"],
        reason=s["reason"],
        department="急诊科" if s["risk"] == RED else "儿科",
        next="立即拨打 120 或就近急诊，不要等待检测。"
        if s["risk"] == RED
        else "记录精神、饮水、尿量和症状变化。" + s["reason"],
        warning=WARNING,
        unknown=list(dict.fromkeys(missing)),
        direction="、".join(topics) + "相关症状，病因未定"
        if s["refs"] and topics
        else "证据不足，无法判断",
        against="单次读数及抗原阴性均不能排除疾病；无可靠排除依据。",
        answers=a,
        measurements=readings,
        refs=s["refs"],
        date=s["date"],
        age=s["age"],
        support=s["turns"],
        history=s["history"],
    )
    return s


def positive(pattern, text):
    for match in re.finditer(pattern, text):
        if not re.search(r"(?:没有|未见|无|否认|没|不伴)$", text[: match.start()]):
            return True
    return False


def message(s, text, guest=False):
    if s["risk"] == RED:
        return s
    k = s["step"]
    t = re.sub(r"\s+", "", text)
    s["turns"].append(
        {"question": question(s).get("prompt", "补充情况"), "answer": text}
    )
    if (
        positive(DANGER, t)
        or text == "有危险信号"
        or (k == "danger" and t in ("有", "是", "有的", "是的", "不能"))
    ):
        return signal(s, "出现或疑似危险信号，停止问询和检测。")
    for topic, pattern in PAT.items():
        if positive(pattern, t) and topic not in s["topics"]:
            s["topics"].append(topic)
    temp = re.search(r"(?<!\d)(3[89]|4\d)(?:\.\d+)?(?:度|℃|°C|$)", t)
    if temp and "发热" not in s["topics"]:
        s["topics"].append("发热")
    if s["months"] < 3 and "发热" in s["topics"]:
        return signal(s, "未满 3 个月并报告发热，需立即评估。")
    if positive(CONCERN, t) or t == "有异常":
        return signal(s, "出现需及时评估的情况，请现在前往儿科就医。", VISIT)
    if k in ("measure", "report"):
        s["flags"].append("有新增描述需重新评估")
        return signal(s, "情况有变化，请尽快联系儿科。", VISIT)
    a = s["answers"]
    a[k] = text if k == "chief" or text in QUESTIONS[k][1] else "不确定"
    if k == "danger" and a[k] != QUESTIONS[k][1][0]:
        return signal(s, "无法确认危险信号，请立即联系急诊评估。", UNKNOWN)
    if k == "chief" and s["months"] < 12:
        return signal(s, "婴儿独立路径，建议现在联系儿科面诊，不等待检测。", VISIT)
    if k == "chief":
        s["refs"] = evidence.search(s["topics"] or ["危险"], s["months"])
        s["model"] = {
            "status": "访客禁用模型"
            if guest
            else ("后台识别中" if s["refs"] else "无适龄依据")
        }

    order = ["danger"]
    if "消化" in s["topics"] or s["model"].get("topic") == "消化":
        order.append("hydration")
    if "呼吸" in s["topics"] or s["model"].get("topic") == "呼吸":
        order.append("breath")
    if s["model"].get("topic") == "呼吸" and "breath" in order:
        order = ["danger", "breath"] + [
            x for x in order if x not in ("danger", "breath")
        ]
    order += ["duration"]
    if s["topics"] == ["发热"] and s["months"] < 60:
        order.append("green")
    for step in order:
        if step not in a and len(a) < 5:
            s["step"] = step
            return s
    s["refs"] = evidence.search(s["topics"], s["months"])
    if not s["topics"] or not s["refs"]:
        return finish(s)
    s["plan"] = (
        ["temperature"] if "发热" in s["topics"] or "消化" in s["topics"] else []
    ) + (["respiratory_rate", "spo2"] if "呼吸" in s["topics"] else [])
    s["step"] = "measure"
    return s


def observe(s, x):
    s["measurements"].append(x)
    if x["quality"] != "valid":
        s["flags"].append("存在质量无效或不明的记录，不能据此判断")
        if s["retries"] == 1:
            return finish(s)
        s["retries"] = 1
        return s
    if x["type"] == "temperature" and x["value"] >= 38 and x["age_months"] < 3:
        return signal(s, "未满 3 个月且体温达到 38°C，需立即评估。")
    if x["type"] in IVD and x["value"] == "阳性":
        s["flags"].append("抗原阳性需专业确认")
    if not s["refs"]:
        s["refs"] = evidence.search(s["topics"] or ["危险"], x["age_months"])
    if (
        x["type"] == "respiratory_rate"
        and 12 < x["age_months"] < 60
        and x["value"] > 40
    ):
        return signal(s, "呼吸频率达到需关注范围，请现在就医评估。", VISIT)
    if s["single"]:
        return finish(s)
    if any(
        p["type"] == x["type"] and p["quality"] == "valid" and p["value"] != x["value"]
        for p in s["measurements"][:-1]
    ):
        s["flags"].append("同项读数不一致")
    if set(s["plan"]) <= {
        p["type"] for p in s["measurements"] if p["quality"] == "valid"
    }:
        return finish(s)
    return s
