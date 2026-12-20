"""Shared checks and isolated acceptance. No external model or real data."""

from pathlib import Path
import os, sys, subprocess, json, sqlite3, urllib.request, shutil, socket

root = Path(__file__).resolve().parents[1]
os.chdir(root)
os.environ["PYTHONUTF8"] = "1"
os.environ["PYTHONIOENCODING"] = "utf-8"
os.environ.pop("LIVE_V3", None)
os.environ.pop("TRIAGE_DB", None)
os.environ.pop("MODEL_URL", None)
Path(".tools").mkdir(exist_ok=True)
Path("reports").mkdir(exist_ok=True)
action = sys.argv[1]


def run(label, *args):
    print("正在运行", label, flush=True)
    with open(".tools/" + label + ".log", "w", encoding="utf-8") as log:
        code = subprocess.call(args, stdout=log, stderr=subprocess.STDOUT)
    print(
        Path(".tools/" + label + ".log").read_text("utf8", errors="replace")[-420:],
        flush=True,
    )
    if code:
        raise SystemExit(f"失败，查看 .tools/{label}.log")


def status(url):
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
            "http://127.0.0.1:" + url, timeout=3
        ) as r:
            return json.load(r)
    except (ValueError, OSError):
        return {}


def available(port):
    try:
        with socket.socket() as s:
            s.bind(("127.0.0.1", port))
    except OSError:
        raise SystemExit(f"端口 {port} 正在使用，请稍后重试")


py = sys.executable
assert sys.version_info[:2] == (3, 12)
import fastapi, sqlalchemy, pydantic, pytest

db = Path(".runtime/xiaoya-v31.db")
if db.exists():
    with sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True) as c:
        assert c.execute("pragma quick_check").fetchone() == ("ok",)
health = status("18087/health")
print(
    "本机服务",
    status("8774/api/v1/status").get("version", "未运行"),
    "模型",
    health.get("id", "离线"),
    "数据库",
    db.exists(),
)
if action == "tests":
    available(8766)
    assert (
        shutil.which("node") and Path("node_modules/@playwright/test/cli.js").is_file()
    )
    run("suite", py, "-m", "pytest", "-q", "--tb=short", "--junitxml=.tools/suite.xml")
    run("build31", "node", "node_modules/typescript/bin/tsc", "--noEmit")
    run("vite31", "node", "node_modules/vite/bin/vite.js", "build")
    run("browser31", "node", "node_modules/@playwright/test/cli.js", "test")
elif action == "eval":
    run("rag31", py, "evaluation/rag.py")
    run("lab31", py, "training/experiment.py")
    run("sources31", py, "evaluation/catalog.py")
    run("fixed31", py, "evaluation/replay.py", "--all")
    run("adaptive31", py, "evaluation/replay.py", "--all", "--dynamic")
    run("quality31", py, "evaluation/quality.py")
elif action == "replay":
    args = sys.argv[2:]
    if "--model" in args and (not health.get("ready") or health.get("busy")):
        raise SystemExit("请先启动本地模型并等待空闲")
    if not args:
        run("baseline31", py, "evaluation/replay.py", "--original", "--all")
        args = ["--all"]
    run("replay31", py, "evaluation/replay.py", *args)
    if (
        Path("reports/rag.json").exists()
        and Path(".tools/replays/v31-rules-all.jsonl").exists()
    ):
        run("quality31", py, "evaluation/quality.py")
elif action == "reports":
    report = Path("reports/V31_QUALITY.html").resolve()
    assert report.is_file(), "请先运行 Run-Evaluation.cmd"
    if "--no-browser" not in sys.argv:
        os.startfile(report)
    print(report)
else:
    raise SystemExit("unknown action")
