"""Run a separate full-stack browser test. Never edit the interactive database."""

from pathlib import Path
import subprocess, os, sys, tempfile, time, json, urllib.request, socket


def ready(url):
    try:
        with urllib.request.urlopen("http://127.0.0.1:" + url, timeout=2) as r:
            return json.load(r)
    except OSError:
        return {}


health = ready("18087/health")
assert health.get("ready") and not health.get("busy"), "本地模型未就绪或忙碌"
with socket.socket() as sock:
    sock.bind(("127.0.0.1", 8775))
with tempfile.TemporaryDirectory() as tmp:
    env = dict(
        os.environ,
        TRIAGE_DB=str(Path(tmp) / "live.db"),
        MODEL_URL="http://127.0.0.1:18087/v1",
        LIVE_V3="1",
    )
    import threading, uvicorn

    os.environ.update(env)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    server = uvicorn.Server(
        uvicorn.Config(
            "backend.main:app", host="127.0.0.1", port=8775, access_log=False
        )
    )
    worker = threading.Thread(target=server.run, daemon=True)
    worker.start()
    try:
        for _ in range(90):
            if ready("8775/api/v1/status").get("version") == "3.1":
                break
            assert worker.is_alive()
            time.sleep(0.5)
        else:
            raise RuntimeError("未能启动隔离服务")
        subprocess.run(
            [
                "node",
                "node_modules/@playwright/test/cli.js",
                "test",
                "tests/lifecycle.spec.ts",
                "-g",
                "全周期",
            ],
            env=env,
            check=True,
        )
    finally:
        server.should_exit = True
        worker.join(25)
        assert not worker.is_alive()
