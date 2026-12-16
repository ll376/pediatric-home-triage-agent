"""Five synthetic encounters on an already running V2 HTTP service."""

from datetime import datetime, timezone, timedelta
from uuid import uuid4
import httpx


def now():
    return datetime.now(timezone(timedelta(hours=8)))


def run():
    with httpx.Client(
        base_url="http://127.0.0.1:8767/api/v1/", trust_env=False, timeout=60
    ) as c:

        def post(path, **data):
            return c.post(path, json=data).raise_for_status().json()

        assert c.get("model").json()["ready"]
        person = post(
            "children",
            nickname="芽芽",
            birth=str(now().date() - timedelta(days=1260)),
            synthetic=True,
        )
        c.headers["X-Child-ID"] = person["id"]
        cases = [
            ("今天咳嗽、鼻塞，呼吸平稳", "无法评估"),
            ("今天发烧，精神好，喝水正常，尿量正常", "居家观察"),
            ("昨天腹泻，吐了两次", "无法评估"),
            ("昨天咳嗽，呼吸正常，同班接触RSV", "无法评估"),
            ("今天咳嗽，呼吸平稳", "紧急就医"),
        ]
        for chief, expected in cases:
            s = post("encounters")
            path = "encounters/" + s["id"]
            for _ in range(16):
                if s["report"]:
                    break
                if s["step"] == "chief":
                    s = post(path + "/messages", text=chief)
                elif expected == "紧急就医" and s["measurements"]:
                    s = post(path + "/messages", text="突然喘不过气，嘴唇发紫")
                elif s["step"] == "measure":
                    task = s["request"]
                    kind = task["test_id"]
                    val = {
                        "temperature": 38.3,
                        "respiratory_rate": 23,
                        "heart_rate": 101,
                        "spo2": 98,
                        "RSV": "阴性",
                    }[kind]
                    s = post(
                        "observations",
                        child_id=person["id"],
                        encounter_id=s["id"],
                        observation_id=str(uuid4()),
                        type=kind,
                        value=val,
                        unit=task["unit"],
                        source="simulated",
                        method="课程研究模拟",
                        quality="valid",
                        metadata=task.get("metadata", {}),
                        device_id=task["device_id"],
                        measured_at=now().isoformat(),
                    )
                else:
                    s = post(path + "/messages", text=s["options"][0])
                print(
                    chief,
                    s["step"],
                    s["model"]["status"],
                    s["model"].get("ms"),
                    s["plan"],
                    flush=True,
                )
                if s["risk"] != "紧急就医":
                    assert s["model"]["status"] == "成功"
            report = c.get(path + "/report").raise_for_status().json()
            assert report["risk"] == expected and report["refs"]
            if "RSV" in chief:
                assert "RSV" in s["valid"] and "RSV_TEXT" in s["model"]["evidence"]
            if expected == "紧急就医":
                assert s["model"]["status"] == "未调用"
            print("完成", expected, flush=True)


if __name__ == "__main__":
    run()
