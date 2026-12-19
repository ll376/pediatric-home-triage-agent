"""Run synthetic multi-turn actors through the actual local provider and FastAPI."""

import os
import json
import tempfile
import uuid
import time
import sys
from datetime import timedelta, datetime
from pathlib import Path
from fastapi.testclient import TestClient

tmp = tempfile.TemporaryDirectory()
os.environ.update(
    TRIAGE_DB=tmp.name + "/eval.db", MODEL_URL="http://127.0.0.1:18087/v1"
)
from backend.main import app, today, CN  # noqa: E402  (requires the isolated DB setting)


# Observations and actor biographies only. No target plan, risk or model reply.
people = [
    (1240, "平静时呼吸比平常快，刚测体温36.6℃"),
    (2320, "安静的时候呼吸次数增多，耳温正常，血氧98%"),
    (1650, "呼吸变快，昨天开始，没发热"),
    (920, "睡着后呼吸频率增加了，有点咳嗽"),
    (1430, "咳嗽，体温为36.7度，呼吸平稳"),
    (1700, "今天有咳嗽，呼吸正常，血氧97%，心率每分钟95次"),
    (2800, "今天咳嗽，呼吸正常，接触甲流"),
    (2800, "今天咳嗽，呼吸正常，没接触过甲流"),
    (2250, "鼻塞和咳嗽两天，家里接触乙流，呼吸正常", {"乙流": "阳性"}),
    (1280, "同班接触RSV，昨天开始咳嗽，呼吸正常", {"RSV": "无效"}),
    (1990, "前天有咽痛、咳嗽，接触新冠，呼吸平稳"),
    (3480, "同班接触甲流，咳嗽七天，呼吸如常"),
    (1720, "鼻子堵，昨天开始，呼吸如常", {}, "哮喘"),
    (1720, "鼻子堵，昨天开始，呼吸如常", {}, "常规疫苗接种记录"),
    (2960, "有点嗓子疼，没发热"),
    (1240, "发热，腋温38.5℃，精神好，喝水正常，尿量正常"),
    (1070, "今天发烧，喝水和精神还可以"),
    (1300, "昨天开始发热，咳嗽，安静时呼吸正常，体温38.4℃"),
    (740, "发热、流鼻涕，呼吸正常，精神好，喝水正常，尿量正常"),
    (1420, "昨天发烧，体温38.2度，不咳嗽"),
    (3000, "今天肚子疼，没发热，没吐了"),
    (1020, "拉了三次水样便，没发烧"),
    (1860, "昨天腹泻，还吐了两次，测得体温36.8度"),
    (1200, "腹泻和发热，量了体温38.3度，今天开始，喝水正常，尿量正常"),
    (1440, "肚子痛，没有咳嗽、发热和呕吐"),
    (3100, "尿痛，没有发热，体温36.6度"),
    (3450, "小便疼，还发烧了两天"),
    (1970, "今天咳嗽，呼吸平稳", {"spo2": 90}),
    (2160, "昨天咳嗽，呼吸正常", {"respiratory_rate": 33}),
    (1580, "今天咳嗽，呼吸平稳", {"interrupt": "刚才抽搐了"}),
    (1520, "昨天鼻塞、咳嗽，呼吸平稳", {"interrupt": "现在嘴唇发紫"}),
    (1120, "发热，今天开始", {"temperature": 40.3}),
    (
        1520,
        "昨天有点咳嗽，呼吸正常",
        {"correct": "刚才说错了，没有咳嗽，其实是腹泻，没发热"},
    ),
    (1740, "说不上来哪里不舒服，刚刚测体温36.6℃", {"clarify": "主要是喉咙疼"}),
    (1320, "腹泻，体温36.5℃", {"hydration": "尿量减少"}),
    (1280, "咳嗽和咽痛，接触乙流，呼吸平稳", {"missing": ["乙流"]}),
]
neg = [
    "没有呼吸困难、发紫、抽搐或叫不醒，能喝水",
    "都没有，可以正常喝水",
    "均无，能喝下",
    "没呼吸困难、抽搐、嘴唇发紫和叫不醒，饮水正常",
]


def run(c, index, profile):
    days, chief, *other = profile
    info = other[0] if other else {}

    def api(path, data=None):
        r = c.request("GET" if data is None else "POST", "/api/v1" + path, json=data)
        r.raise_for_status()
        return r.json()

    cid = api(
        "/children",
        dict(
            nickname="合成", birth=str(today() - timedelta(days=days)), synthetic=True
        ),
    )["id"]
    c.headers["X-Child-ID"] = cid
    if len(other) > 1:
        api("/records/conditions", dict(text=other[1], at=datetime.now(CN).isoformat()))
    s = api("/encounters", dict(unavailable=info.get("missing", [])))
    log = []
    used = False
    for turn in range(17):
        if s["report"]:
            break
        k = s["step"]
        q = s.get("prompt", k)
        event = chief if not turn else None
        if k == "measure":
            if info.get("interrupt") and s["measurements"]:
                event = info["interrupt"]
            elif info.get("correct") and not used:
                event = info["correct"]
                used = True
            else:
                task = s["request"]
                name = task["test_id"]
                value = info.get(
                    name,
                    dict(
                        temperature=38.3,
                        spo2=98,
                        respiratory_rate=22,
                        heart_rate=102,
                        systolic=103,
                        diastolic=67,
                    ).get(name, "阴性"),
                )
                event = dict(
                    type=name,
                    value=value,
                    source="simulated",
                    unit=task["unit"],
                    device_id=task["device_id"],
                    quality="valid",
                )
                s = api(
                    "/observations",
                    dict(
                        **event,
                        child_id=cid,
                        encounter_id=s["id"],
                        observation_id=str(uuid.uuid4()),
                        measured_at=datetime.now(CN).isoformat(),
                        method="合成研究",
                        metadata=task.get("metadata", {}),
                    ),
                )
        elif turn:
            event = info.get(
                k,
                neg[index % len(neg)]
                if k == "danger"
                else "没有" + s["clarify"]
                if k == "confirm"
                else s["options"][0],
            )
        if isinstance(event, str):
            s = api("/encounters/" + s["id"] + "/messages", {"text": event})
        log.append(
            dict(
                prompt=q,
                input=event,
                facts=s.get("assertions"),
                event=s.get("last_event"),
                danger_screen=s.get("screen"),
                exposure=s.get("exposure"),
                validated=s["valid"],
                notice=s.get("notice", ""),
                question_count=s["questions"],
                answers=s["answers"],
                reported=s.get("reported"),
                history=s["history"],
                topics=s["topics"],
                gaps=s.get("gaps"),
                refs=[x["id"] for x in s["refs"]],
                model=s["model"],
                attempts=s.get("attempts", {}),
                interpretation=s["interpretations"][-1:]
                if isinstance(event, dict)
                else [],
                trace=[x["tool"] for x in s["trace"] if x["revision"] == s["revision"]],
                evidence_text={x["id"]: x["body"] for x in s["refs"]},
                review=s["decisions"][-1],
                offered=[x["test_id"] for x in s.get("choices", [])],
                excluded=s["excluded"],
                action=s["step"],
                risk=s["risk"],
                reason=s["reason"],
            )
        )
    assert s["report"] and len(log) >= 2
    return dict(
        case=index + 1,
        days=days,
        hardware=hw,
        events=log,
        stop=s["end_reason"],
        risk=s["risk"],
        questions=s["questions"],
    )


if __name__ == "__main__":
    path = Path(".tools/acceptance-events")
    path.mkdir(exist_ok=True)
    with TestClient(app) as c:
        hw = c.get("/api/v1/model").json()["hardware"]
        assert hw.get("id") == "huatuo3"
        print(hw, flush=True)
        for index, p in enumerate(people):
            if sys.argv[1:] and str(index + 1) not in sys.argv[1:]:
                continue
            start = time.time()
            r = run(c, index, p)
            records = r["events"]
            calls = [e["model"] for e in records if e["model"]["status"] == "成功"]
            print(
                index + 1,
                len(calls),
                len(records),
                r["risk"],
                round(time.time() - start, 1),
                [x["action"] for x in records],
                flush=True,
            )
            (path / f"{index + 1:02}.json").write_text(
                json.dumps(r, ensure_ascii=False), encoding="utf8"
            )
    tmp.cleanup()
