"""Same synthetic cases through FastAPI and an actual localhost LLM. Run python -m scripts.compare."""

import os, json, subprocess, tempfile, uuid, statistics
from datetime import datetime, timedelta
from pathlib import Path
from fastapi.testclient import TestClient

tmp = tempfile.TemporaryDirectory()
os.environ["TRIAGE_DB"] = tmp.name + "/comparison.db"
from backend.main import app, today, CN

cases = [
    ("呼吸", "今天咳嗽、鼻塞，呼吸平稳", 1400, "无法评估"),
    ("发热", "今天发烧，精神好，喝水正常，尿量正常", 1300, "居家观察"),
    ("消化", "昨天腹泻，还吐了两次", 2400, "无法评估"),
    ("抗原", "昨天咳嗽，同班接触甲流，呼吸正常", 2800, "无法评估"),
    ("中断", "今天咳嗽，呼吸平稳", 1500, "紧急就医"),
    ("组合", "发烧咳嗽", 1700, "无法评估"),
    ("病史", "昨天咳嗽，呼吸正常", 1900, "建议就医"),
    ("新生儿", "发热", 19, "紧急就医"),
]
values = {
    "temperature": 38.4,
    "spo2": 98,
    "respiratory_rate": 23,
    "heart_rate": 108,
    "甲流": "阴性",
}


def vram():
    return int(
        subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"]
        )
        .decode()
        .splitlines()[0]
    )


with TestClient(app) as c:

    def api(path, data=None):
        r = c.request("GET" if data is None else "POST", "/api/v1" + path, json=data)
        assert r.status_code == 200, (r.status_code, r.text[:200])
        return r.json()

    info = api("/model")
    assert info["provider"] == "local" and info["ready"], info
    model = info["hardware"]["id"]
    result = dict(model=info["hardware"], vram_mib=[vram()], cases=[], evidence={})
    for label, chief, days, expected in cases:
        cid = api(
            "/children",
            dict(
                nickname="合成" + label,
                birth=str(today() - timedelta(days=days)),
                synthetic=True,
            ),
        )["id"]
        c.headers["X-Child-ID"] = cid
        if label == "病史":
            api(
                "/records/conditions",
                dict(text="哮喘", at=datetime.now(CN).isoformat()),
            )
        s = api("/encounters", {})
        log = []
        seen = 0
        for _ in range(16):
            if s["report"]:
                break
            if label == "中断" and s["measurements"]:
                event = "现在喘不过气"
            elif s["step"] == "chief":
                event = chief
            elif s["step"] == "measure":
                event = s["request"]
            else:
                event = s["options"][0]
            if isinstance(event, str):
                s = api("/encounters/" + s["id"] + "/messages", {"text": event})
            else:
                k = event["test_id"]
                s = api(
                    "/observations",
                    dict(
                        observation_id=str(uuid.uuid4()),
                        child_id=cid,
                        encounter_id=s["id"],
                        device_id=event["device_id"],
                        type=k,
                        value=values[k],
                        unit=event["unit"],
                        measured_at=datetime.now(CN).isoformat(),
                        source="simulated",
                        quality="valid",
                        method="合成研究",
                        metadata=event.get("metadata", {}),
                    ),
                )
                event = [k, values[k]]
            for r in s["refs"]:
                result["evidence"][r["id"]] = r["body"]
            log.append(
                dict(
                    input=event,
                    step=s["step"],
                    plan=s["plan"],
                    model=s["model"],
                    confirmed=s["确认"],
                    tools=[x["tool"] for x in s["trace"][seen:]],
                )
            )
            seen = len(s["trace"])
            print(
                label,
                event,
                s["step"],
                s["model"].get("status"),
                s["model"].get("ms"),
                s["model"].get("accepted"),
                flush=True,
            )
        report = api("/encounters/" + s["id"] + "/report")
        result["vram_mib"].append(vram())
        result["cases"].append(
            dict(
                name=label,
                log=log,
                risk=report["risk"],
                expected=expected,
                reason=report["reason"],
                directions=report["differential"],
                data=report["interpretations"],
            )
        )
        Path("docs/" + model + ".json").write_text(
            json.dumps(result, ensure_ascii=False, indent=1), encoding="utf8"
        )
        assert s["risk"] == expected
        if label == "抗原":
            assert "甲流" in s["valid"]
    info = api("/model")
    calls = [
        x["model"]
        for case in result["cases"]
        for x in case["log"]
        if "ms" in x["model"]
    ]
    good = [x for x in calls if "proposal" in x]
    result["metrics"] = dict(
        calls=info["calls"],
        valid=len(good),
        tokens=info["tokens"],
        cost=info["cost"],
        median_ms=statistics.median(x["ms"] for x in calls),
        max_ms=max(x["ms"] for x in calls),
        accepted_tests=sum("test" in x["accepted"] for x in good),
    )
    print(result["metrics"])
    Path("docs/" + model + ".json").write_text(
        json.dumps(result, ensure_ascii=False, indent=1), encoding="utf8"
    )
    assert good and result["metrics"]["accepted_tests"] > 0
tmp.cleanup()
