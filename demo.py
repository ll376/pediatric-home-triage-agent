"""Run a real, local end-to-end smoke test against the running application."""

import json
import time
import uuid
from datetime import datetime, timedelta, timezone

import httpx


def run():
    now = lambda: datetime.now(timezone(timedelta(hours=8)))
    with httpx.Client(base_url="http://127.0.0.1:8765/api/v1/", trust_env=False) as api:

        def post(path, **data):
            return api.post(path, json=data).raise_for_status().json()

        p = post(
            "children",
            birth=str(now().date() - timedelta(days=1100)),
            nickname="小禾（合成）",
            synthetic=True,
        )
        api.headers["X-Child-ID"] = p["id"]
        for chief in [
            "孩子今天一直咳嗽",
            "拉肚子三次",
            "发热",
            "孩子嘴唇发紫，呼吸困难",
        ]:
            s = post("encounters")
            path = "encounters/" + s["id"]
            s = post(path + "/messages", text=chief)
            for _ in range(100):
                if s["model"]["status"] != "后台识别中":
                    break
                time.sleep(0.2)
                s = api.get(path).raise_for_status().json()
            if "发紫" not in chief:
                assert s["model"]["status"] == "成功", s["model"]
            else:
                assert s["risk"] == "紧急就医" and s["model"]["status"] == "未调用"
            while "options" in s:
                s = post(path + "/messages", text=s["options"][0])
            for typ in s["plan"]:
                val, unit = {
                    "temperature": (38.1, "°C"),
                    "respiratory_rate": (24, "次/分钟"),
                    "spo2": (98, "%"),
                }[typ]
                s = post(
                    "observations",
                    observation_id=str(uuid.uuid4()),
                    child_id=p["id"],
                    encounter_id=s["id"],
                    device_id="sim-01",
                    type=typ,
                    value=val,
                    unit=unit,
                    source="simulated",
                    quality="valid",
                    method="软件模拟",
                    metadata={},
                    measured_at=now().isoformat(),
                )
            report = api.get(path + "/report").raise_for_status().json()
            assert report["refs"] and report["risk"]
            print(
                json.dumps(
                    [
                        chief,
                        s["model"],
                        s["plan"],
                        report["risk"],
                        [d["id"] for d in report["refs"]],
                    ],
                    ensure_ascii=False,
                ),
                flush=True,
            )


if __name__ == "__main__":
    run()
