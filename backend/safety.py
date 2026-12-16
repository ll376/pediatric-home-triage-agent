import re
from datetime import date


RED = "紧急就医"
VISIT = "建议就医"
UNKNOWN = "无法评估"
HOME = "居家观察"
WARNING = "若呼吸困难、口唇发紫、抽搐、叫不醒、无法喝水或喝什么都吐，立即拨打 120 或就近急诊。"
DANGER = r"失去知觉|没有意识|意识模糊|无法唤醒|呼吸时胸口凹陷|不省人事|无法进水|水也喝不下|无法吞咽|喘不上气|喘不过气|呼吸不顺|口周青紫|嘴巴变紫|抽筋|人事不省|昏睡不醒|意识丧失|不省人事|喝啥吐啥|水都喝不了|呼吸不了|停止呼吸|呼吸微弱|呼吸吃力|呼吸很快|呼吸困难|不能唤醒|叫不起来|呼吸(?:很|非常|特别)?(?:困难|费力|急促|暂停|停止|不畅)|喘(?:不[上过来]|憋|不过|不上)|气促|鼻扇|三凹征|胸[壁口].{0,4}凹陷|窒息|不呼吸|没[有了]?呼吸(?!困难|费力|急促|暂停|不畅)|发绀|紫绀|(?:嘴|唇|脸).{0,5}(?:紫|蓝|青)|抽搐|抽风|惊厥|意识(?:不清|障碍|模糊)|昏迷|叫不醒|唤不醒|无反应|没[有]?反应|嗜睡|昏厥|喝不[进下]|无法(?:喝|饮|进食|吃奶)|不能(?:喝|饮|吃奶)|拒奶|(?:喝|吃|喂).{0,6}(?:都吐|就吐|全吐)|呕血|吐血|呕吐绿色|颈部僵硬|按压不褪色|休克|失去意识"
CONCERN = "尿少|尿量减少|尿很少|无尿|没尿|精神差|精神不好|反应弱|血便|便血|持续腹痛|剧痛|频繁呕吐|皮疹|呼吸快|呼吸增快|吃奶减少|加重|脱水|哭闹不止"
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


DANGER += r"|发紫|喘不动|喘得厉害|憋气|呼吸停了|吸不上气|呼吸不来|怎么叫都不醒|意识丧失|失去反应|晕倒|晕厥|倒地不起|昏倒|失去知觉|叫不应|突然没了反应|不省人事|抽起了风|喝不了|不能进水|完全喝不下|胆汁样呕吐|脖子硬|按压不退色|四肢冰凉|反复惊跳|抽了起来"
DANGER += r"|(?:水|奶|东西).{0,4}(?:咽不下|吞不下)|(?:喊|叫|摇|拍).{0,4}不醒|(?:晕|昏)过去|没了意识|失去意识|意识丢失|突然不动了|呼之不应|没有应答|一口水也咽不下|呼吸断断续续"
PATTERNS = {
    "咳嗽": "咳",
    "鼻塞": "鼻塞|鼻涕|鼻子堵",
    "咽痛": "嗓子疼|咽痛|喉咙痛|喉咙疼",
    "喘息": "喘息|喘鸣",
    "发热": "发热|发烧|高烧|低烧|烧到|高热|低热|体温升高|烧了",
    "腹泻": "腹泻|拉肚子|稀便|水样便|拉稀",
    "呕吐": "呕吐|吐了|反胃",
    "腹痛": "腹痛|肚子疼|肚子痛",
    "尿痛": "尿痛|尿频|小便疼",
}
GROUPS = {
    "呼吸": ["咳嗽", "鼻塞", "咽痛", "喘息"],
    "消化": ["腹泻", "呕吐", "腹痛"],
    "发热": ["发热"],
    "排尿": ["尿痛"],
}


def status(text, match):
    prefix = text[: match.start()]
    if re.search("不确定|不清楚|好像|可能|不知道", prefix[-6:]):
        return "未知"
    if re.search(
        "(没有|没|不|无|未见|否认|不伴|不是|并非|不再)(明显|再|出现|过|了)?$", prefix
    ):
        return "否认"
    return "确认"


def positive(pattern, text):
    return any(status(text, x) != "否认" for x in re.finditer(pattern, text))


def check_red_flags(s, text):
    v = re.sub(r"[\s\u200b]", "", text)
    if (
        positive(DANGER, v)
        or v == "有危险信号"
        or (
            s["step"] == "danger"
            and v in ("是", "是的", "有的", "有", "不能", "喝不下")
        )
    ):
        return RED, "出现或疑似危险信号，停止非必要检测。", "CN"
    if positive(CONCERN, v):
        return VISIT, "有需及时面诊的异常表现，请现在联系儿科。", "CN"


def extract_medical_facts(s, text):
    v = re.sub(r"\s+", "", text)
    a = s["answers"]
    facts = s["facts"]
    k = s["step"]
    if not s["turns"]:
        a["chief"] = text
    for sentence in re.split("[，。；,;]|但是|其实|更正|说错了|后来|现在", v):
        # Shared negation only spans an uninterrupted list of symptom words.
        terms = re.split(r"、|以及|和|及|或", sentence)
        if len(terms) > 1 and re.search(
            r"(?:没有|否认|不伴|未见|无)(?:咳嗽|咳|鼻塞|咽痛|发烧|发热|腹泻|腹痛|呕吐|尿痛)$",
            terms[0],
        ):
            for i in range(1, len(terms)):
                if not re.fullmatch(
                    r"咳嗽|咳|鼻塞|咽痛|发烧|发热|腹泻|腹痛|呕吐|尿痛", terms[i]
                ):
                    break
                terms[i] = "没有" + terms[i]
            sentence = "、".join(terms)
        for name, regex in PATTERNS.items():
            for hit in re.finditer(regex, sentence):
                facts[name] = status(sentence, hit)
        temp = re.search(
            r"(?:体温(?:是|为|有)?|烧到|烧了|(?=\d+(?:\.\d+)?(?:度|℃|°C)))(?<!\d)((?:3[89]|4\d)(?:\.\d+)?)(?:度|℃|°C|$)",
            sentence,
        )
        if temp and status(sentence, temp) == "确认":
            facts["发热"] = "确认"
            s["reported_temperature"] = float(temp.group(1))
        if re.search("没有发热|没发烧|没烧|退烧了", sentence):
            facts["发热"] = "否认"
        if re.search("哮喘|免疫缺陷|先心病", sentence):
            s["reported_history"] = sentence[:48]
    if re.search(
        "均无|都没有|没有这些|没有上述|没有危险|全都没有|都无|都没|均没有|以上都没有", v
    ) and re.search(
        "能喝|喝水正常|喝水没问题|能正常喝|可以喝|饮水正常|正常喝水|喝得下", v
    ):
        a["danger"] = "均无，能喝下"
    if re.search("呼吸如常|呼吸正常|呼吸和平时一样|呼吸平稳|呼吸和以前一样", v):
        a["breath"] = "呼吸如常"
    if re.search("饮水尿量正常|喝水和尿量正常|喝水正常.*尿量正常", v) and re.search(
        "无上述异常|无血便.*无腹痛|没有血便.*没.*腹痛", v
    ):
        a["hydration"] = "饮水尿量正常，无上述异常"
    if re.search(
        "精神饮水尿量都正常|精神好.*喝水正常.*尿量正常|精神、饮水和排尿都如常", v
    ):
        a["activity"] = "精神饮水尿量都正常"

    d = re.findall(
        r"(今天|刚刚|刚才|昨晚|昨天|前天|[一二两三四五六七八九十\d]+(?:个小时|小时|天|日|周))",
        v,
    )
    if d:
        specific = [
            value
            for value in d
            if re.search(r"小时|[天日周]$", value)
            and value not in ("今天", "昨天", "前天")
        ]
        a["duration"] = specific[-1] if specific else d[-1]
        if v in ("2至4天", "5天或更久"):
            a["duration"] = text
    if re.search("轻微|有点|不严重", v):
        s["severity"] = "轻"
    elif re.search("严重|剧烈|很厉害", v):
        s["severity"] = "重"
    if k not in ("measure", "chief", "report") and k not in a:
        a[k] = "不确定"
    s["topics"] = [
        topic
        for topic, keys in GROUPS.items()
        if any(facts.get(x) == "确认" for x in keys)
    ]
    for key in ("确认", "否认", "未知"):
        s[key] = [name for name, val in facts.items() if val == key]


def related(s):
    pattern = []
    if "呼吸" in s["topics"]:
        pattern += ["哮喘", "肺病", "先心", "心脏病", "早产"]
    if s["topics"]:
        pattern += ["免疫缺陷", "免疫抑制", "肿瘤", "化疗"]
    return [
        x
        for x in s["records"].get("conditions", [])
        if any(p in x for p in pattern) and not re.search("否认|没有|无哮喘", x)
    ]


def interpret_test_result(x):
    typ, v, m = x["type"], x["value"], x["age_months"]

    def out(message, ref, risk=""):
        return dict(type=typ, text=message, ref=ref, risk=risk)

    if x["quality"] != "valid":
        return out("信号未验证，未纳入判断。", "")
    if typ in IVD and x.get("source") == "manual":
        return out(
            "手动转录，试剂适龄与说明书未经核实，不能解释为确诊或排除。",
            "IVDLIMIT",
            VISIT if v == "阳性" else "",
        )
    if typ in IVD:
        return out(
            "阳性仅提供抗原线索，需结合病程及专业评估。"
            if v == "阳性"
            else "阴性不能排除感染。",
            "KIT" if m >= 6 else "CN",
            VISIT if v == "阳性" else "",
        )
    if typ == "temperature":
        if m < 3 and v >= 38:
            return out("未满三个月且体温达到高风险条件，立即急诊。", "F3", RED)
        if v >= 40:
            return out("高温记录需现在联系儿科核实，尤其注意反复升高。", "AAP", VISIT)
        if m < 6 and v >= 39:
            return out("低龄婴儿体温需及时面诊。", "F6", VISIT)
        return out("单次体温不能判断严重程度。", "NG143" if m < 60 else "CN")
    if 60 <= m < 144 and typ in ("heart_rate", "respiratory_rate"):
        boundary = (
            (130 if m < 72 else 120 if m < 96 else 115)
            if typ == "heart_rate"
            else (29 if m < 72 else 27 if m < 96 else 25)
        )
        if v >= boundary or typ == "heart_rate" and v < 60:
            return out(
                "达到学龄期疑似感染评估中的警示读数，请立即由专业人员核查，单项不能判断脓毒症。",
                "SCHOOL",
                VISIT,
            )
        return out(
            "已按学龄组核对。该项不能独立排除风险，需结合感染表现和测量条件。", "SCHOOL"
        )
    if typ == "respiratory_rate":
        if 12 < m < 60 and v > 40:
            return out("安静呼吸计数需立即由儿科复核，哭闹会影响读数。", "RATE", VISIT)
        return out("需结合月龄、安静状态与呼吸费力表现。", "VITAL")
    if typ == "heart_rate":
        if m < 60 and v > (160 if m < 12 else 150 if m < 24 else 140):
            return out("达到发热评估中的心率警示范围，请尽快面诊复核。", "HR", VISIT)
        return out("心率受年龄和活动影响，单次读数不作排除依据。", "VITAL")
    if typ == "spo2":
        if v < 92:
            return out(
                "低氧读数需立即专业评估，不能等待重测。",
                "NG9" if m < 24 else "SEPSIS",
                RED,
            )
        if m < 60 and v <= 95:
            return out("血氧需结合发热及呼吸情况尽快复核。", "LUNG", VISIT)
        return out("需核对探头与环境，单次读数不能排除异常。", "SEPSIS")
    if typ == "systolic" and m >= 144 and v <= 90:
        return out("达到急诊评估中的低收缩压警示条件。", "SBP", RED)
    return out(
        "需使用适龄袖带、成对复核，缺少身高百分位和临床场景，无法判定。", "SEPSIS"
    )
