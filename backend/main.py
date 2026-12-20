import asyncio
import json
import os
import secrets
import subprocess
import sys
import threading
import time
from contextlib import asynccontextmanager, suppress
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import storage as db, provider, planner, tools, evidence as kb
from . import triage as t, episodes as life
from .adapter import bridges


@asynccontextmanager
async def lifespan(app):
    async def cleanup():
        while True:
            await asyncio.sleep(60)
            clean()
            provider.cleanup()

    task = asyncio.create_task(cleanup())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
        provider.sessions.clear()
        guests.clear()
        db.engine.dispose()


app = FastAPI(
    lifespan=lifespan,
    title="小芽 · 合成病例研究 API",
    version="3.1.0-dev",
    description="仅用于合成病例。请求受保护资源时传入 X-Child-ID，访客另传 X-Guest-Token。",
)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)
app.include_router(provider.router)
lock = threading.RLock()
guests = {}
CN = timezone(timedelta(hours=8))


def today():
    return datetime.now(CN).date()


def uid():
    return str(uuid4())


def require(ok, msg="未找到记录", status=404):
    if not ok:
        raise HTTPException(status, msg)


@app.middleware("http")
async def local(request: Request, call_next):
    origin = request.headers.get("origin")
    # A link from a course handout may open a static page. Keep API requests same-origin.
    landing = (
        request.method == "GET"
        and request.url.path
        in {"/", "/delivery.html", "/quality", "/cases.html", "/docs"}
        and request.headers.get("sec-fetch-mode") == "navigate"
        and request.headers.get("sec-fetch-dest") == "document"
    )
    if not landing and (
        origin
        and origin != f"{request.url.scheme}://{request.headers.get('host')}"
        or request.headers.get("sec-fetch-site") == "cross-site"
    ):
        return JSONResponse({"detail": "仅同源访问"}, 403)
    if int(request.headers.get("content-length", "0")) > 2100000:
        return JSONResponse({"detail": "请求过大"}, 413)
    response = await call_next(request)
    response.headers.update(
        {
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "X-Frame-Options": "DENY",
        }
    )
    return response


@app.exception_handler(RequestValidationError)
async def validation(request, exc):
    return JSONResponse({"detail": "请核对必填项、数值、日期及单位"}, 422)


class Body(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        allow_inf_nan=False,
        str_max_length=500,
    )


class Child(Body):
    nickname: str = Field(min_length=1, max_length=24)
    birth: date
    sex: Literal["男", "女", "未填"] = "未填"
    height: float | None = Field(None, gt=0)
    weight: float | None = Field(None, gt=0)
    synthetic: Literal[True]


class Entry(Body):
    text: str = Field(min_length=1, max_length=200)
    at: AwareDatetime


class Start(Body):
    entry: Literal["description", "device"] = "description"
    single: bool = False
    unavailable: list[str] = Field(default_factory=list, max_length=10)


class Msg(Body):
    text: str = Field(min_length=1, max_length=300)


class Observation(Body):
    observation_id: str = Field(min_length=1, max_length=80)
    child_id: str
    encounter_id: str
    device_id: str
    type: str
    value: float | str
    unit: str
    measured_at: AwareDatetime
    source: Literal["simulated", "manual", "device"]
    quality: Literal["valid", "invalid", "unknown"]
    method: str = Field(min_length=1, max_length=60)
    metadata: dict[str, str] = Field(default_factory=dict, max_length=10)


def owner(x_child_id: str = Header(), x_guest_token: str = Header(default="")):
    return x_child_id, x_guest_token


Auth = Depends(owner)


def guest(auth):
    cid, key = auth
    if not cid.startswith("guest-"):
        return None
    with lock:
        g = guests.get(key)
        clean()
        require(g and g["id"] == cid and time.monotonic() - g["last"] < 1800)
        g["last"] = time.monotonic()
        return g


def clean():
    with lock:
        for key, g in list(guests.items()):
            if time.monotonic() - g["last"] >= 1800:
                del guests[key]


def child(c, cid):
    result = db.rows(c, "children", key=cid)
    require(result)
    return result[0]


def regular(auth, cid):
    require(auth[0] == cid and not cid.startswith("guest-"))


def valid_birth(b):
    require(
        0 <= t.age(str(b), today())[0] < 156, "只支持 0 至未满 13 周岁合成病例", 422
    )


api = "/api/v1"


@app.get(api + "/status")
def status():
    clean()
    return {
        "mode": "仅合成病例",
        "version": "3.1",
        "model": os.getenv("MODEL_NAME", "HuatuoGPT · 以 /model 实测为准"),
        "date": today(),
        "review": "未临床验证",
    }


@app.get(api + "/public-health")
def bulletin():
    """Archived bibliographic record. Never consumed by triage."""
    return dict(
        title="中国流感监测周报 · 2025 年第 52 周（第 889 期）",
        region="全国",
        period_end="2025-12-28",
        cached="2026-12-15",
        expired=True,
        source="https://www.chinacdc.cn/jksj/jksj04_14249/202512/t20251231_314388.html",
    )


@app.get(api + "/devices")
def devices():
    return db.devices + bridges.devices()


@app.get(api + "/evidence")
def evidence():
    with db.engine.connect() as c:
        return db.rows(c, "evidence_sources")


@app.get(api + "/children")
def children():
    with db.engine.connect() as c:
        return db.rows(c, "children")


@app.post(api + "/children")
def create(body: Child):
    valid_birth(body.birth)
    data = dict(id=uid(), **body.model_dump(mode="json"))
    with lock, db.engine.begin() as c:
        db.put(c, "children", data["id"], data)
        life.profile(c, data)
    return data


@app.put(api + "/children/{cid}")
def edit(cid: str, body: Child, auth=Auth):
    regular(auth, cid)
    valid_birth(body.birth)
    data = dict(id=cid, **body.model_dump(mode="json"))
    with lock, db.engine.begin() as c:
        child(c, cid)
        db.put(c, "children", cid, data)
        life.profile(c, data)
    return data


@app.delete(api + "/children/{cid}")
def erase(cid: str, auth=Auth):
    regular(auth, cid)
    with lock, db.engine.begin() as c:
        require(db.remove(c, "children", cid))
    return {"deleted": True}


@app.get(api + "/children/{cid}")
def export(cid: str, auth=Auth):
    regular(auth, cid)
    with db.engine.connect() as c:
        return {
            "child": child(c, cid),
            **{
                name: db.rows(c, name, cid)
                for name in db.owned
                if name != "original_files"
            },
        }


@app.post(api + "/records/{kind}")
@app.put(api + "/records/{kind}/{rid}")
def record(kind: str, body: Entry, rid: str = "", auth=Auth):
    cid = auth[0]
    regular(auth, cid)
    require(kind in db.kinds)
    with lock, db.engine.begin() as c:
        child(c, cid)
        if rid:
            require(db.rows(c, kind, cid, rid))
        item = dict(id=rid or uid(), child_id=cid, **body.model_dump(mode="json"))
        db.put(c, kind, item["id"], item, cid)
    return item


@app.delete(api + "/records/{kind}/{rid}")
def delete_record(kind: str, rid: str, auth=Auth):
    regular(auth, auth[0])
    require(kind in db.kinds)
    with lock, db.engine.begin() as c:
        require(db.remove(c, kind, rid, auth[0]))
    return {"deleted": True}


@app.post(api + "/guests")
def new_guest(body: Child):
    valid_birth(body.birth)
    clean()
    key = secrets.token_urlsafe(32)
    cid = "guest-" + uid()
    with lock:
        require(len(guests) < 100, "访客会话过多", 429)
        guests[key] = dict(
            id=cid, birth=str(body.birth), last=time.monotonic(), cases={}
        )
    return dict(id=cid, token=key)


@app.delete(api + "/guests")
def exit_guest(auth=Auth):
    with lock:
        require(guest(auth))
        del guests[auth[1]]
    return {"deleted": True}


def view(s):
    prompt = t.question(s)
    return {**s, **prompt}


@app.post(api + "/encounters")
def begin(body: Start, auth=Auth):
    cid = auth[0]
    eid = uid()

    def init(s):
        s.update(
            entry=body.entry, free_measure=body.entry == "device" and not body.single
        )
        if s["free_measure"]:
            s["step"] = "measure"

    with lock:
        g = guest(auth)
        if g:
            g["cases"][eid] = s = t.start(
                cid,
                eid,
                g["birth"],
                today(),
                body.single,
                {},
                unavailable=body.unavailable,
            )
            init(s)
        else:
            with db.engine.begin() as c:
                profile = child(c, cid)
                valid_birth(profile["birth"])
                history = {
                    kind: [r["text"] for r in db.rows(c, kind, cid)]
                    for kind in db.kinds[:4]
                }
                s = t.start(
                    cid,
                    eid,
                    profile["birth"],
                    today(),
                    body.single,
                    history,
                    profile,
                    [
                        r
                        for r in db.rows(c, "observations", cid)
                        if r.get("healthy_confirmed")
                    ],
                    body.unavailable,
                )
                init(s)
                life.create(c, s)
                db.put(c, "encounters", eid, s, cid)
        return view(s)


def change(auth, eid, action=None, obs=None):
    from copy import deepcopy

    cid = auth[0]
    with lock:
        g = guest(auth)
        if g:
            require(eid in g["cases"])
            s = deepcopy(g["cases"][eid])
            if obs:
                require(
                    all(
                        r["observation_id"] != obs.observation_id
                        for case in g["cases"].values()
                        for r in case["measurements"]
                    ),
                    "重复事件",
                    409,
                )
            if action:
                action(s)
            g["cases"][eid] = s
        else:
            with db.engine.begin() as c:
                cases = db.rows(c, "encounters", cid, eid)
                require(cases)
                s = cases[0]
                if (
                    action
                    and s.get("policy") == "3.1"
                    and not s["risk"]
                    and not s.get("defer_action")
                ):
                    profile = child(c, cid)
                    valid_birth(profile["birth"])
                    m, d = t.age(profile["birth"], today())
                    s.update(
                        profile=profile,
                        birth=profile["birth"],
                        months=m,
                        days=d,
                        date=str(today()),
                        age=f"{d} 天"
                        if m < 1
                        else f"{m} 个月"
                        if m < 24
                        else f"{m // 12} 岁 {m % 12} 个月",
                        records={
                            kind: [r["text"] for r in db.rows(c, kind, cid)]
                            for kind in db.kinds[:4]
                        },
                    )
                    prior = [
                        x
                        for x in db.rows(c, "health_episodes", cid)
                        if x["id"] != eid and x.get("status") == "ARCHIVED"
                    ]
                    s["prior_topics"] = [
                        p["title"][:40] for p in prior[-5:] if p.get("title")
                    ]
                    s["baseline"] = t.tx.get_health_baseline(
                        s,
                        previous=[
                            x
                            for x in db.rows(c, "observations", cid)
                            if x.get("healthy_confirmed")
                        ],
                    )
                    s["history"] = t.tx.get_health_history(s)
                if obs:
                    require(
                        not db.rows(c, "observations", key=obs.observation_id),
                        "重复事件",
                        409,
                    )
                if action:
                    action(s)
                    if obs:
                        db.put(
                            c,
                            "observations",
                            obs.observation_id,
                            s["measurements"][-1],
                            cid,
                        )
                    life.sync(c, s)
                    db.put(c, "encounters", eid, s, cid)
                    if s["report"]:
                        db.put(
                            c,
                            "reports",
                            eid,
                            dict(id=eid, child_id=cid, **s["report"]),
                            cid,
                        )
        return view(s)


@app.get(api + "/encounters/{eid}")
def current(eid: str, auth=Auth):
    return change(auth, eid)


@app.get(api + "/knowledge")
def knowledge(q: str = "呼吸", months: int = 36, region: str = ""):
    require(0 <= months < 156 and 0 < len(q) <= 100, "月龄或检索词无效", 422)
    hits = kb.search(q.split(), months, region=region or None)
    return dict(
        documents=len({x["doc"] for x in kb.ROWS}),
        chunks=len(kb.ROWS),
        full_text=sum(x["kind"] == "原文短引" for x in kb.ROWS),
        ready=bool(kb.search(["危险"], months)),
        hits=hits,
        embedding="BGE-small-zh-v1.5 · ONNX"
        if any(r.get("semantic") for r in hits)
        else "字符向量回退",
        tests=planner.REGISTRY,
        tools=tools.SCHEMAS,
        coverage=sorted(set(x["scene"] for x in kb.ROWS)),
    )


def enhance(auth, result, key):
    skip = (
        auth[0].startswith("guest-")
        or result["risk"] == t.RED
        or not result["refs"]
        or result["signals"]
        or result["single"]
        or result.get("pair_pending")
        or result.get("free_measure")
        or result["risk"] == t.VISIT
        or result["answers"].get("danger") == "不确定"
        or "含非医学指令，需人工核实" in result["flags"]
        or result.get("end_reason") == "用户拒绝继续"
    )
    outcome = None if skip else provider.propose(result, key)

    def apply(s):
        if s["revision"] == result["revision"] and s["risk"] == result["risk"]:
            if outcome is not None:
                t.apply_model(s, outcome)
            elif s.get("defer_action"):
                t.commit_action(s)
            t.log_decision(s)

    return change(auth, result["id"], apply)


@app.post(api + "/encounters/{eid}/messages")
def send(eid: str, body: Msg, auth=Auth, key=Depends(provider.session)):
    changed = False

    def receive(s):
        nonlocal changed
        revision = s["revision"]
        s["free_measure"] = False
        if not s["risk"]:
            s["defer_action"] = True
        t.message(s, body.text, auth[0].startswith("guest-"))
        changed = s["revision"] != revision

    result = change(auth, eid, receive)
    return enhance(auth, result, key) if changed else result


@app.post(api + "/encounters/{eid}/finish")
def finish(eid: str, auth=Auth):
    def stop(s):
        require(
            s["step"] == "measure"
            and (
                s["single"]
                or "danger" in s["answers"]
                or s.get("policy") == "3.1"
                and bool(s["turns"])
            ),
            "尚未完成安全筛查",
            409,
        )
        s["revision"] += 1
        s["end_reason"] = "用户选择提前结束"
        t.finish(s)
        t.log_decision(s)

    return change(auth, eid, stop)


@app.get(api + "/encounters/{eid}/report")
def report(eid: str, auth=Auth):
    s = change(auth, eid)
    require(s["report"], "报告尚未生成", 409)
    return s["report"]


@app.post(api + "/observations")
def observe(
    body: Observation,
    auth=Auth,
    key=Depends(provider.session),
    x_device_proof: str = Header(default="", max_length=512),
):
    require(body.child_id == auth[0])
    require(
        not isinstance(body.value, str) or body.type in t.IVD,
        "数值必须使用 JSON number",
        422,
    )

    def add(s):
        require(s["step"] == "measure", "不在等待检测阶段", 409)
        if s.get("pair_pending") or (s["single"] and s.get("plan") == ["diastolic"]):
            first = next(
                x
                for x in reversed(s["measurements"])
                if x["type"] == "systolic" and x["quality"] == "valid"
            )
            require(
                body.type == "diastolic"
                and body.device_id == first["device_id"]
                and body.source == "simulated"
                and isinstance(body.value, float)
                and (body.quality != "valid" or body.value < first["value"]),
                "请核对配对设备与舒张压，舒张压应低于收缩压",
                422,
            )
        x = body.model_dump(mode="json")
        day = body.measured_at.astimezone(CN).date()
        m, days = t.age(s["birth"], day)
        require(
            body.measured_at <= datetime.now(CN)
            and str(day) == s["date"]
            and 0 <= m < 156,
            "仅接收本次预检当日且不晚于当前的测量",
            422,
        )
        if body.source == "device":
            require(
                bridges.verified(x.copy(), x_device_proof),
                "外接设备未登记或凭据无效",
                409,
            )
        x.update(age_months=m, age_days=days)
        if body.source == "manual":
            require(body.device_id == "manual", "手动来源不匹配", 422)
        else:
            d = next(
                (
                    d
                    for d in devices()
                    if d["id"] == body.device_id and d["source"] == body.source
                ),
                None,
            )
            require(
                d and d["connected"] and body.metadata.get("connection") != "offline",
                "设备未连接或未注册",
                409,
            )
            require(
                d["min_month"] <= m < d["max_exclusive"] and body.type in d["types"],
                "设备不适用于当前年龄或类型",
                422,
            )
        if body.type in t.IVD:
            require(
                body.source == "manual"
                or ("呼吸" in s["topics"] and body.type in s["plan"]),
                "模拟抗原需要有效检测任务",
                422,
            )
            require(
                (
                    body.source == "manual"
                    or (
                        body.device_id == "sim-ivd"
                        and body.metadata == planner.KIT
                        and (s["single"] or body.type in s["plan"])
                    )
                )
                and body.unit == "定性"
                and body.value in ["阳性", "阴性", "无效", "未测", "未检测"]
                and all(
                    body.metadata.get(k, "").strip()
                    for k in ["kit", "sample", "age", "ifu"]
                ),
                "请补齐试剂信息，请核对研究试剂适用性",
                422,
            )
            if body.value in ["无效", "未测", "未检测"]:
                x["quality"] = "invalid"
        else:
            require(
                t.UNITS.get(body.type) == body.unit
                and isinstance(body.value, float)
                and body.value > 0
                and (body.type != "spo2" or body.value <= 100),
                "请核对类型、单位和数值格式",
                422,
            )
        if not s["single"]:
            s["defer_action"] = True
            s["free_measure"] = False
        t.observe(s, x)

    return enhance(auth, change(auth, body.encounter_id, add, body), key)


@app.post(api + "/parse")
async def parse(request: Request, auth=Auth):
    regular(auth, auth[0])
    with db.engine.connect() as c:
        child(c, auth[0])
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        require(len(data) <= 2000000, "文件上限 2 MB", 413)
    try:
        result = await run_in_threadpool(
            subprocess.run,
            [sys.executable, "-I", str(Path(__file__).with_name("parse.py"))],
            input=bytes(data),
            capture_output=True,
            timeout=5,
            check=True,
        )
        return json.loads(result.stdout)
    except (subprocess.SubprocessError, ValueError):
        raise HTTPException(422, "无法安全解析该文件")


@app.get("/quality", include_in_schema=False)
def quality_page():
    from fastapi.responses import FileResponse

    path = Path("reports/V31_QUALITY.html")
    require(path.is_file(), "请先运行 Run-Evaluation.cmd")
    return FileResponse(path)


@app.get(api + "/dev/{eid}", include_in_schema=False)
def inspect_event(
    eid: str, request: Request, auth=Auth, x_dev_token: str = Header(default="")
):
    expected = os.getenv("XIAOYA_DEV_TOKEN", "")
    require(
        bool(request.client)
        and request.client.host in ("127.0.0.1", "::1")
        and len(expected) >= 24
        and secrets.compare_digest(x_dev_token.encode(), expected.encode())
        and not auth[0].startswith("guest-"),
        "仅本机授权研发模式",
        403,
    )
    s = change(auth, eid)
    return dict(
        episode=eid,
        age=s["age"],
        history=bool(s["history"]),
        facts=s["facts"],
        signals=s.get("safety_state", {}),
        rules=s["signals"],
        evidence=[x["id"] for x in s["refs"]],
        gaps=s.get("question_cards", {}),
        pending=s.get("choices", []),
        excluded=s.get("excluded", {}),
        review=s.get("model_review"),
        steps=s.get("decisions", []),
    )


from .routes import register  # noqa: E402

register(app, Auth, regular, lock, change, child, Body)
if Path("dist-v31").is_dir():
    app.mount("/", StaticFiles(directory="dist-v31", html=True), name="web")
