"""Span-based assertions. The safety screen and dialogue consume the same event."""

import re
import unicodedata

NEG = re.compile(
    r"(?:没有|没|否认|未曾|未见|未|并无|无|不伴|不再|不是|并非|不)(?:出现|发现|发生|过|了|任何|明显的?|再|伴有)*$"
)
DOUBT = re.compile(
    r"(?:不确定|不知道|可能|好像|说不准|不清楚|怀疑|似乎|有没有|是否|不能排除).{0,5}$"
)
LINK = re.compile(r"(?:、|及|或|和|以及|或者|也|与|过|等|症状|现象|情况|表现)+$")
BREAK = re.compile(
    r"[。！!；;？?\n]|但是|(?<!喘)不过|可是|然而|只是|后来|现在|其实|更正|说错了|突然|刚才|刚刚|反而|但"
)
NEG_END = re.compile(
    r"^(?:这些|的)?(?:情况|表现|症状|现象)?(?:都|均|全都|也)?(?:没有|无|未见|不存在|没出现|没有出现)(?:了|过)?$"
)
NUMBER = r"(\d{1,3}(?:\.\d+)?)"
VALUE = r"(?:测得|测了|读数|为|约|是|:|有|到|了|每分钟|每分|大概)*"
METRICS = {
    "temperature": re.compile(
        r"(?:体温|温度|腋温|耳温|额温|烧到|烧了|(?=\d+(?:\.\d+)?(?:度|°C)))"
        + VALUE
        + NUMBER
        + r"(?:度|°C|摄氏度|C|(?=$|[，,、]))",
        re.I,
    ),
    "heart_rate": re.compile(
        r"(?:心率|脉搏|心跳)"
        + VALUE
        + NUMBER
        + r"(?:bpm|次(?:/分(?:钟)?)?)?(?![\d.%])",
        re.I,
    ),
    "spo2": re.compile(
        r"(?:血氧(?:饱和度)?|SpO2)" + VALUE + NUMBER + r"%?(?![\d.])", re.I
    ),
    "respiratory_rate": re.compile(
        r"(?:呼吸(?:频率|次数)?|每分钟呼吸)"
        + VALUE
        + NUMBER
        + r"(?:次(?:/分(?:钟)?)?)?(?![\d.%])"
    ),
    "blood_pressure": re.compile(
        r"血压" + VALUE + NUMBER + r"[/比]" + NUMBER + r"(?:mmHg)?", re.I
    ),
}


def normalize(text):
    return re.sub(r"[\s\u200b]", "", unicodedata.normalize("NFKC", text))


def polarity(before):
    if DOUBT.search(before):
        return "未知"
    if NEG.search(before):
        return "否认"
    return "确认"


def spans(sentence, lexicon):
    # Resolve overlaps by consuming the longest medical concept at each offset.
    hits = sorted(
        (m.start(), -m.end(), k, m.group())
        for k, rx in lexicon.items()
        for m in re.finditer(rx, sentence)
    )
    group = []
    end = -1
    for pos, negative_end, key, label in hits:
        if pos < end:
            continue
        gap = sentence[max(end, 0) : pos]
        if not LINK.fullmatch(gap):
            if group and NEG_END.fullmatch(gap.rstrip(",，")):
                for x in group:
                    x["status"] = "否认"
            group = []
        state = group[-1]["status"] if group else polarity(gap)
        end = -negative_end
        row = dict(concept=key, span=label, status=state)
        group.append(row)
        yield row
    if group and NEG_END.fullmatch(sentence[end:].rstrip(",，")):
        for x in group:
            x["status"] = "否认"


def parse(text, lexicon, units):
    raw = normalize(text)

    mentions = []
    readings = []
    for clause in BREAK.split(raw):
        if not clause:
            continue
        # Bind a trailing collective negation to contiguous bare concepts only.
        # A fresh predicate, contrast or time marker always ends the list.
        parts = re.split("[,，]", clause)
        for i in range(len(parts) - 1, 0, -1):
            if not re.search(r"(?:都没有|均无|均没有|全无)(?:了|过)?$", parts[i]):
                continue
            prior = parts[i - 1]
            mentions_before = list(spans(prior, lexicon))
            if (
                mentions_before
                and "、".join(x["span"] for x in mentions_before) == prior
            ):
                parts[i - 1] += "、" + parts[i]
                parts[i] = ""
        for part in parts:
            if not part:
                continue
            mentions.extend(list(spans(part, lexicon)))
            for key, rx in METRICS.items():
                for hit in rx.finditer(part):
                    status = polarity(part[: hit.start()])
                    if status == "否认":
                        continue
                    for name, num in zip(
                        ("systolic", "diastolic")
                        if key == "blood_pressure"
                        else (key,),
                        hit.groups(),
                    ):
                        v = float(num)
                        if (
                            v <= 0
                            or (name == "spo2" and v > 100)
                            or (name == "temperature" and not 25 <= v <= 50)
                        ):
                            status = "未知"
                        readings.append(
                            dict(
                                type=name,
                                value=v,
                                unit=units[name],
                                source="caregiver",
                                quality="unknown",
                                status=status,
                                span=hit.group(),
                                historical=bool(
                                    re.search(
                                        "昨天|昨晚|前天|之前|上次", part[: hit.start()]
                                    )
                                ),
                            )
                        )
    return dict(mentions=mentions, readings=readings)


def merge(s, event, patterns, groups):
    facts = s["facts"]
    for x in event["mentions"]:
        if x["concept"] in patterns:
            facts[x["concept"]] = x["status"]
        else:
            s.setdefault("screen", {})[x["span"]] = x["status"]
    for r in event["readings"]:
        if r["status"] != "确认":
            s["flags"].append("自述读数需核实")
            continue
        if not r["historical"]:
            s.setdefault("reported", {})[r["type"]] = r
            if r["type"] == "temperature":
                s["reported_temperature"] = r["value"]
        if r["type"] == "temperature" and r["value"] >= 38:
            facts["发热"] = "确认"
    s["assertions"] = {k: facts.get(k, "未提及") for k in patterns}
    s["topics"] = [
        topic
        for topic, keys in groups.items()
        if any(facts.get(k) == "确认" for k in keys)
    ]
    for key in ("确认", "否认", "未知"):
        s[key] = [k for k, val in facts.items() if val == key]
