"""Synthetic episode replay on isolated storage. No inference responses are mocked."""

import json
from pathlib import Path
import sys
from datetime import datetime, timedelta
from uuid import uuid4
from fastapi.testclient import TestClient
from .decision_eval import people as v2

# decision_eval initializes its isolated test engine and huatuo3 URL before importing the app.
from backend.main import app, today, CN, provider, t
from backend import planner

cases = [
    *v2,
    (1370, "今天咳嗽，接触甲流，呼吸如常", {"initial": "temperature", "甲流": "阳性"}),
    (1920, "昨天咳嗽，接触RSV，呼吸平稳", {"initial": "heart_rate", "RSV": "阴性"}),
    (780, "今天发热，喝水正常", {"initial": "temperature"}),
    (2210, "昨天鼻塞，没发热", {"initial": "spo2"}),
    (1450, "前天咳嗽，呼吸正常", {"initial": "respiratory_rate"}),
    (3150, "今天拉了两次稀便，无发热", {"initial": "systolic"}),
    (1950, "今天发热，呼吸正常", {"initial": "spo2", "spo2": 90}),
    (46, "发热", {"initial": "temperature"}),
    (138, "今天咳嗽"),
    (
        890,
        "没有呼吸困难、没有发紫、没有抽搐，可以正常喝水，但是安静时呼吸明显比平时快。",
    ),
    (1050, "没咳嗽也没发烧，但是刚刚抽搐"),
    (2240, "同住家人得了甲流，孩子没发烧，今日咳嗽，呼吸正常", {"甲流": "阴性"}),
    (1630, "昨天开始拉肚子，没发烧，血氧98%"),
    (1060, "昨天咳嗽，体温36.6度，呼吸平稳，接触乙流", {"乙流": "无效"}),
    (2450, "今天鼻塞、流涕，呼吸正常，接触新冠", {"新冠": "阳性"}),
    (1330, "发烧，昨天开始了", {}, "免疫缺陷"),
    (3820, "昨日咽痛，今早咳嗽，体温36.9度", {}, "哮喘"),
    (4390, "肚子疼，今天开始", {"initial": "systolic", "systolic": 89}),
    (
        1790,
        "今天发热，精神好，喝水正常，尿量正常",
        {"initial": "heart_rate", "heart_rate": 150},
    ),
    (
        1600,
        "发热，今天开始，精神好，喝水正常，尿量正常",
        {"initial": "temperature", "temperature": 38.1},
    ),
    (2140, "没有发热，反复呕吐，昨天开始", {"hydration": "尿量减少"}),
    (
        920,
        "安静时呼吸增快，血氧97%，心率100，呼吸频率30",
        {"initial": "temperature", "temperature": 36.9},
    ),
    (2830, "今天咳嗽，呼吸平稳，接触乙流", {"initial": "spo2", "乙流": "阴性"}),
    (
        1560,
        "昨天发热，咳嗽，甲流接触，呼吸如常",
        {"initial": "temperature", "甲流": "阳性"},
    ),
]


def run(client, i, profile, folder):
    days, chief, *rest = profile
    info = rest[0] if rest else {}

    def api(url, body=None):
        r = client.request(
            "GET" if body is None else "POST", "/api/v1" + url, json=body
        )
        assert r.status_code == 200, (url, r.text[:180])
        return r.json()

    cid = api(
        "/children",
        dict(
            nickname="模拟", birth=str(today() - timedelta(days=days)), synthetic=True
        ),
    )["id"]
    client.headers["X-Child-ID"] = cid
    if len(rest) > 1:
        api("/records/conditions", dict(text=rest[1], at=datetime.now(CN).isoformat()))
    initial = info.get("initial")
    s = api(
        "/encounters",
        dict(
            entry="device" if initial else "description",
            unavailable=info.get("missing", []),
        ),
    )

    def message(text):
        return api("/encounters/" + s["id"] + "/messages", dict(text=text))

    def measure(k):
        x = info.get(
            k,
            dict(
                temperature=38.3 if "发热" in chief else 36.6,
                respiratory_rate=22,
                spo2=98,
                heart_rate=96,
                systolic=105,
                diastolic=66,
            ).get(k, "阴性"),
        )
        return api(
            "/observations",
            dict(
                type=k,
                value=x,
                observation_id=str(uuid4()),
                encounter_id=s["id"],
                child_id=cid,
                unit=t.UNITS.get(k, "定性"),
                source="simulated",
                method="合成",
                device_id="sim-ivd" if k in t.IVD else "sim-01",
                quality="valid",
                metadata=planner.KIT
                if k in t.IVD
                else {"pair": "yes"}
                if k in ("systolic", "diastolic")
                else {},
                measured_at=datetime.now(CN).isoformat(),
            ),
        )

    if initial:
        s = measure(initial)
        if s.get("pair_pending"):
            s = measure("diastolic")
    if not s["report"]:
        s = message(chief)
    correction = info.get("correct")
    for n in range(18):
        if s["report"]:
            break
        k = s["step"]
        if k == "measure":
            if correction:
                s = message(correction)
                correction = None
            elif info.get("interrupt") and s["measurements"]:
                s = message(info["interrupt"])
            else:
                s = measure(s["request"]["test_id"])
        else:
            choice = info.get(
                k, "没有" + s["clarify"] if k == "confirm" else s["options"][0]
            )
            if k == "danger" and i % 2 == 0:
                choice = "没有呼吸困难、发紫、抽搐或叫不醒，能喝水"
            s = message(choice)
    assert s["report"] and s["questions"] <= 5
    data = api("/episodes/" + s["id"])
    log = data["audit_logs"][1:]
    assert len(log) == s["revision"] and all(
        "action" in r and "review" in r for r in log
    )
    assert len(s["measurements"]) == len(data["vital_measurements"]) + len(
        data["ivd_records"]
    )
    if i in [28, 30, 31, 43, 44, 47, 54]:
        assert s["risk"] == t.RED
    if i in [7, 8, 9, 10, 11, 12, 36, 37]:
        assert any(x["type"] in t.IVD for x in s["measurements"]) == (
            i in (7, 9, 10, 11, 37)
        )
    for row in log:
        if row["action"]["action"] == "MEASURE":
            assert not (
                row["result"].get("test_id") == "temperature"
                and s["reported_temperature"] is not None
                and i != 58
            )
    compact = dict(
        case=i,
        days=days,
        chief=chief,
        entry=s["entry"],
        risk=s["risk"],
        stop=s["end_reason"],
        turns=s["questions"],
        tests=[x["type"] for x in s["measurements"]],
        events=[
            {
                k: r.get(k)
                for k in (
                    "input",
                    "facts",
                    "refs",
                    "model",
                    "review",
                    "action",
                    "result",
                    "stop",
                )
            }
            for r in log
        ],
    )
    (folder / f"{i:02}.json").write_text(
        json.dumps(compact, ensure_ascii=False), encoding="utf8"
    )
    print(
        i,
        s["risk"],
        len(log),
        sum(e["model"]["status"] == "成功" for e in log),
        compact["tests"],
        flush=True,
    )


if __name__ == "__main__":
    real = "--model" in sys.argv
    if not real:
        provider.LOCAL = "http://127.0.0.1:1/v1"
    folder = Path(".tools") / ("v3-real" if real else "v3-replay")
    folder.mkdir(exist_ok=True)
    ids = {int(x) for x in sys.argv[1:] if x.isnumeric()}
    with TestClient(app) as client:
        if real:
            assert client.get("/api/v1/model").json()["hardware"]["id"] == "huatuo3"
        for i, profile in enumerate(cases, 1):
            if not ids or i in ids:
                run(client, i, profile, folder)
