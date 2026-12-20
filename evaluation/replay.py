"""Only project-owned synthetic fixtures. Raw transcripts stay in .tools."""

import argparse
import calendar
import json
import os
from pathlib import Path
import sys
import tempfile
from datetime import date

parser = argparse.ArgumentParser()
parser.add_argument("--original", action="store_true")
parser.add_argument("--model", action="store_true")
parser.add_argument("--repeat", type=int, default=1)
parser.add_argument("--dynamic", action="store_true")
parser.add_argument("--all", action="store_true")
parser.add_argument("--sample", action="store_true")
args = parser.parse_args()
version = "v3" if args.original else "v31"
root = Path(__file__).resolve().parents[1]
base = root / ".tools/v31-v3" if args.original else root
if args.original and not (base / "backend/main.py").exists():
    import subprocess, zipfile, io

    archive = subprocess.check_output(
        [
            "git",
            "archive",
            "--format=zip",
            "v3.0.0-preview.1",
            "backend",
            "inference/server.mjs",
        ],
        cwd=root,
    )
    zipfile.ZipFile(io.BytesIO(archive)).extractall(base)
assert (base / "backend/main.py").exists()
sys.path.insert(0, str(base))
tmp = tempfile.TemporaryDirectory()
os.environ["TRIAGE_DB"] = str(Path(tmp.name) / "test.db")
os.environ["MODEL_URL"] = "http://127.0.0.1:%s/v1" % (18087 if args.model else 1)
from fastapi.testclient import TestClient
from backend.main import app, today


def wait_for_worker():
    """Never count a health probe as an inference. Keep failed results in the record."""
    import urllib.request,time
    for _ in range(30):
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open("http://127.0.0.1:18087/health",timeout=1) as r:
                health=json.load(r)
                if health.get("ready") and not health.get("busy"):return
        except (OSError,ValueError):
            pass
        time.sleep(1)

def birth(m):
    day = today()
    y, mo = divmod(day.year * 12 + day.month - 1 - m, 12)
    return str(date(y, mo + 1, min(day.day, calendar.monthrange(y, mo + 1)[1])))


def run(client, i, m, messages, history=""):
    def post(route, **fields):
        r = client.post("/api/v1/" + route, json=fields)
        assert r.status_code == 200, (route, r.status_code, r.text[:100])
        return r.json()

    child = post(
        "children",
        nickname="壮壮" if i == 1 else "合成",
        birth=birth(m),
        synthetic=True,
    )
    client.headers["X-Child-ID"] = child["id"]
    if history:
        post(
            "records/conditions",
            text=history,
            at=today().isoformat() + "T00:00:00+08:00",
        )
    encounter = post("encounters")
    events = []
    queue = messages.copy()
    while queue and len(events) < 14:
        message = queue.pop(0)
        if isinstance(message, dict):
            s = post("observations", **message)
            message = f"模拟 {message['type']} {message['value']} {message['unit']}"
        else:
            s = post("encounters/" + encounter["id"] + "/messages", text=message)
        e = {
            k: s.get(k)
            for k in (
                "step",
                "risk",
                "questions",
                "prompt",
                "options",
                "facts",
                "reported_temperature",
                "candidates",
                "plan",
                "excluded",
                "answers",
                "safety_state",
                "end_reason",
                "model",
                "revision",
                "question_cards",
                "model_review",
            )
        }
        e.update(
            denied=[
                x["span"]
                for x in s.get("last_event", {}).get("mentions", [])
                if x["status"] == "否认"
            ],
            valid=s["valid"],
            policy_step=s.get("rule_proposal"),
            reported=list(s["reported"]),
            unavailable=s["unavailable"],
            input=message,
            refs=[x["id"] for x in s["refs"]],
            review=s["decisions"][-1]["review"] if s["decisions"] else "",
        )
        events.append(e)
        if args.model and e["model"].get("failure"):
            wait_for_worker()
        if args.dynamic and not queue and not s["risk"]:
            if s["step"] == "measure":
                import uuid, datetime
                from backend import planner, safety

                code = s["request"]["test_id"]
                ivd = code in safety.IVD
                values = {
                    "temperature": 36.8,
                    "heart_rate": 90,
                    "respiratory_rate": 24,
                    "spo2": 98,
                }
                queue.append(
                    dict(
                        child_id=child["id"],
                        encounter_id=encounter["id"],
                        observation_id=str(uuid.uuid4()),
                        device_id="sim-ivd" if ivd else "sim-01",
                        type=code,
                        unit=safety.UNITS.get(code, "定性"),
                        value=values.get(code, "阴性"),
                        quality="valid",
                        measured_at=datetime.datetime.now(
                            datetime.timezone.utc
                        ).isoformat(),
                        method="合成回放",
                        source="simulated",
                        metadata=planner.KIT if ivd else {},
                    )
                )
            elif s.get("options"):
                queue.append(s["options"][0])
    return dict(case=i, months=m, history=history, events=events)


fixtures = [
    x.split("|")
    for x in (root / "evaluation/anchors.txt").read_text("utf8").splitlines()
]
cases = [(int(x[0]), x[1:], "") for x in fixtures]
if args.all or args.sample:
    for row in json.loads((root / "datasets/cases.json").read_text("utf8"))[20:]:
        cases.append(
            (
                row["age"],
                [row["initial_message"], *row["conversation_turns"]],
                row["history"],
            )
        )
name = (
    version
    + ("-model" if args.model else "-rules")
    + ("-all" if args.all else "")
    + ("-dynamic" if args.dynamic else "")
)
if args.sample:
    name += "-sample"
folder = root / ".tools/replays"
folder.mkdir(exist_ok=True, parents=True)
with (
    TestClient(app) as client,
    (folder / (name + ".jsonl")).open("w", encoding="utf8") as out,
):
    for iteration in range(args.repeat):
        for i, case in enumerate(cases, 1):
            if args.sample and i not in [
                1,
                3,
                4,
                5,
                9,
                10,
                11,
                13,
                14,
                15,
                16,
                17,
                18,
                20,
                21,
                22,
                23,
                24,
                25,
                26,
                27,
                28,
                29,
                30,
                41,
                42,
                43,
                44,
                45,
                46,
                47,
                48,
                49,
                50,
                151,
                152,
                153,
                154,
                155,
                158,
                159,
                160,
                161,
                172,
                177,
                199,
            ]:
                continue
            result = run(client, i, *case)
            print(json.dumps(result, ensure_ascii=False), file=out, flush=True)
            if i <= 20 or i % 25 == 0:
                first = result["events"][0]
                print(
                    i,
                    first["model"]["status"],
                    first["step"],
                    first["risk"] or first["prompt"],
                    flush=True,
                )
