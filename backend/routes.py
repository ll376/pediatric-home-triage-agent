"""Lifecycle API, registered on the same app, with the same child and guest boundary."""

import base64
import hashlib
import re
from datetime import date
from typing import Literal
from fastapi import Request, Response, Depends
from . import provider
from pydantic import Field, field_validator
from starlette.concurrency import run_in_threadpool
from . import episodes as life, storage as db, safety, documents
from .episodes import check, get, now


def register(app, auth, regular, lock, change, child, Body):
    prefix = "/api/v1/episodes"

    class Step(Body):
        op: Literal[
            "note", "visited", "recover", "track", "task", "complete", "archive"
        ]
        text: str = ""
        confirm: bool = False
        task_id: str = ""
        task_status: Literal["active", "paused", "cancelled", "done"] = "active"
        due: str = ""
        current: str = ""
        mood: str = ""
        food: str = ""
        drink: str = ""
        urine: str = ""
        sleep: str = ""
        medication: str = ""
        revisit: str = ""

        @field_validator("due")
        @classmethod
        def valid_day(cls, v):
            if v:
                date.fromisoformat(v)
            return v

    class Lab(Body):
        name: str = Field(min_length=1, max_length=50)
        value: str = Field(min_length=1, max_length=50)
        unit: str = ""
        reference: str = ""

    class Confirmation(Body):
        hospital: str = Field(min_length=1, max_length=100)
        date: date
        advice: str = Field(min_length=1, max_length=300)
        current: str = ""
        rows: list[Lab] = Field(max_length=40)
        confirm: Literal[True]

    class Switch(Body):
        mode: Literal["device", "description"]

    class Consent(Body):
        confirm: Literal[True]

    @app.post("/api/v1/encounters/{eid}/entry")
    def switch(eid: str, b: Switch, owner=auth):
        def apply(s):
            check(
                not s["single"]
                and not s["risk"]
                and not s.get("defer_action")
                and not s.get("pair_pending"),
                "正在评估或已结束，无法切换",
                409,
            )
            if b.mode == "device":
                if not s.get("free_measure"):
                    s["resume_step"] = s["step"]
                    s["resume_request"] = s.get("request")
                s.update(step="measure", free_measure=True, request=None)
            else:
                check(s.get("free_measure"), "请继续当前问询", 409)
                s.update(
                    step=s.pop("resume_step", "chief"),
                    request=s.pop("resume_request", None),
                    free_measure=False,
                )

        return change(owner, eid, apply)

    @app.get(prefix)
    def episodes(owner=auth):
        cid = owner[0]
        regular(owner, cid)
        with db.engine.connect() as c:
            child(c, cid)
            return sorted(
                db.rows(c, "health_episodes", cid),
                key=lambda x: x["updated"],
                reverse=True,
            )

    @app.get(prefix + "/{eid}")
    def detail(eid: str, owner=auth):
        regular(owner, owner[0])
        with db.engine.connect() as c:
            return life.bundle(c, owner[0], eid)

    def follow_up(data, session_key):
        ep = data["episode"]
        if ep["status"] != "RECOVERY" or ep.get("alert"):
            return data
        cid, eid = ep["child_id"], ep["id"]
        with db.engine.connect() as c:
            case = get(c, "encounters", cid, eid)
        # Supply only bounded, confirmed structured observations. No OCR, advice or document text in the prompt.
        case["turns"] = []
        case["records"] = {}
        case["answers"] = {}
        case["tasks"] = case["candidates"] = case["choices"] = []
        case["gaps"] = ep["latest"].get("missing", [])
        recent = data["recovery_records"][-1] if data["recovery_records"] else {}
        clinical = data["clinical_records"][-1] if data["clinical_records"] else {}
        metrics = [
            (documents.metric(x["name"]), x["value"], x["unit"])
            for x in clinical.get("rows", [])
            if clinical.get("date") == now()[:10]
            and documents.metric(x["name"])
            and re.fullmatch(r"[0-9.]{1,6}", x["value"])
            and x["unit"] in (*safety.UNITS.values(), "℃")
        ]
        case["months"] = safety.age(
            data["profile"]["birth"], date.fromisoformat(now()[:10])
        )[0]
        refs = life.evidence.search(
            ["康复", "复诊", "饮水", ep["title"]], case["months"]
        )
        case["refs"] = refs[:8]
        if not case["refs"]:
            return data
        ids = {r["id"] for r in case["refs"]}
        primary = next(
            (k for k in ("CHECK", "CARE", "RELAPSE", "CN", "GI") if k in ids),
            case["refs"][0]["id"],
        )
        choices = {"FOLLOW_UP": dict(label="按已核实医嘱观察变化", ref=primary)}
        for key, label in {
            "DRINK": "饮水",
            "URINE": "尿量",
            "ACTIVITY": "精神状态",
            "FOOD": "饮食",
            "SLEEP": "睡眠",
        }.items():
            if label in case["gaps"]:
                choices[key] = dict(label=label, ref=primary)
        case["recovery"] = dict(
            choices=choices,
            structured=dict(
                confirmed_metrics=metrics,
                observations=[
                    (x["type"], x["value"])
                    for x in recent.get("readings", [])
                    if x["status"] == "确认" and not x.get("historical")
                ],
                checkins=len(data["recovery_records"]),
            ),
        )
        if provider.get(session_key)["cfg"].provider != "local":
            return data
        outcome = provider.propose(case, session_key)
        choice = choices.get(outcome.get("route"))
        with lock, db.engine.begin() as c:
            live = get(c, "health_episodes", cid, eid)
            if live["sequence"] != ep["sequence"] or live["status"] != "RECOVERY":
                return life.bundle(c, cid, eid)
            accepted = bool(
                choice
                and choice["ref"] == outcome.get("proposal", {}).get("cite")
                and choice["ref"] in ids
            )
            live["review_model"] = dict(
                status=outcome["status"], selected=choice["label"] if accepted else ""
            )
            if accepted and choice["label"] in case["gaps"]:
                labels = [choice["label"]] + [
                    n for n in case["gaps"] if n != choice["label"]
                ]
                live["followup"] = "下次请补充" + "、".join(labels[:2])
            for ref in case["refs"]:
                life.write(c, live, "medical_evidence", ref, eid + "-" + ref["id"])
            life.audit(
                c,
                live,
                "康复观察重点复核",
                dict(
                    input=case["recovery"]["structured"],
                    facts=case["gaps"],
                    refs=sorted(ids),
                    model=outcome,
                    review="核对医嘱边界和待补信息" if accepted else "保留安全层建议",
                    action=live["latest"],
                    result=live.get("followup", "按已核实医嘱记录"),
                ),
            )
            return life.bundle(c, cid, eid)

    @app.post(prefix + "/{eid}/actions")
    def update(eid: str, b: Step, owner=auth, session_key=Depends(provider.session)):
        regular(owner, owner[0])
        with lock, db.engine.begin() as c:
            data = life.transition(c, owner[0], eid, b)
        return follow_up(data, session_key) if b.op in ("recover", "track") else data

    @app.delete(prefix + "/{eid}")
    def delete(eid: str, b: Consent, owner=auth):
        cid = owner[0]
        regular(owner, cid)
        with lock, db.engine.begin() as c:
            get(c, "health_episodes", cid, eid)
            for name in db.event_tables[1:] + ["original_files"]:
                for x in life.related(c, name, cid, eid):
                    db.remove(c, name, x["id"], cid)
            for x in db.rows(c, "observations", cid):
                if x["encounter_id"] == eid:
                    db.remove(c, "observations", x["observation_id"], cid)
            for name in ["reports", "encounters", "health_episodes"]:
                db.remove(c, name, eid, cid)
            p = get(c, "health_profiles", cid, cid)
            p["archives"] = [x for x in p["archives"] if x["id"] != eid]
            db.put(c, "health_profiles", cid, p, cid)
        return {"deleted": True}

    @app.post("/api/v1/baseline/{oid}")
    def baseline(oid: str, b: Consent, owner=auth):
        cid = owner[0]
        regular(owner, cid)
        with lock, db.engine.begin() as c:
            x = get(c, "observations", cid, oid)
            s = get(c, "encounters", cid, x["encounter_id"])
            check(
                s["single"]
                and x["quality"] == "valid"
                and x["type"] in safety.UNITS
                and not safety.interpret_test_result(x)["risk"]
                and not (x["type"] == "temperature" and x["value"] >= 38)
                and not s["flags"]
                and not s["turns"]
                and s["risk"] not in (safety.RED, safety.VISIT),
                "仅健康期独立、合格且无警示的测量可加入基线",
                422,
            )
            check(
                not any(
                    e["status"] != "ARCHIVED"
                    for e in db.rows(c, "health_episodes", cid)
                ),
                "请先处理当前健康事件",
                409,
            )
            x["healthy_confirmed"] = True
            db.put(c, "observations", oid, x, cid)
            db.put(c, "health_baselines", oid, dict(**x, confirmed_at=now()), cid)
            return x

    @app.post(prefix + "/{eid}/hospital")
    async def upload(eid: str, request: Request, owner=auth):
        cid = owner[0]
        regular(owner, cid)

        def allowed(c):
            ep = get(c, "health_episodes", cid, eid)
            check(
                ep["status"] in ("AWAITING_HOSPITAL_REPORT", "RECOVERY"),
                "请先确认已就医",
                409,
            )
            return ep

        with db.engine.connect() as c:
            allowed(c)
        raw = bytearray()
        async for chunk in request.stream():
            raw.extend(chunk)
            check(len(raw) <= 2000000, "文件上限 2 MB", 413)
        draft = await run_in_threadpool(documents.parse, bytes(raw))
        with lock, db.engine.begin() as c:
            ep = allowed(c)
            row = life.write(
                c,
                ep,
                "hospital_reports",
                dict(
                    at=now(),
                    confirmed=False,
                    sha256=hashlib.sha256(raw).hexdigest(),
                    **draft,
                ),
            )
            life.write(
                c,
                ep,
                "original_files",
                dict(
                    content=base64.b64encode(raw).decode("ascii"),
                    format=draft["format"],
                ),
                row["id"],
            )
            life.audit(
                c,
                ep,
                "保存医院报告草稿",
                dict(result=row["id"], review="未核实，不参加判断"),
            )
            return row

    @app.get(prefix + "/{eid}/hospital/{rid}")
    def original(eid: str, rid: str, owner=auth):
        regular(owner, owner[0])
        with db.engine.connect() as c:
            row = get(c, "original_files", owner[0], rid)
            check(row["episode_id"] == eid)
            return Response(
                base64.b64decode(row["content"]),
                media_type="application/octet-stream",
                headers={
                    "Content-Disposition": "attachment; filename=report."
                    + row["format"].lower()
                },
            )

    @app.post(prefix + "/{eid}/hospital/{rid}/confirm")
    def confirm(
        eid: str,
        rid: str,
        b: Confirmation,
        owner=auth,
        session_key=Depends(provider.session),
    ):
        cid = owner[0]
        regular(owner, cid)
        with lock, db.engine.begin() as c:
            ep = get(c, "health_episodes", cid, eid)
            row = get(c, "hospital_reports", cid, rid)
            check(row["episode_id"] == eid)
            check(
                not row["confirmed"]
                and ep["status"] in ("AWAITING_HOSPITAL_REPORT", "RECOVERY"),
                "请核对报告状态",
                409,
            )
            check(
                get(c, "children", cid, cid)["birth"] <= str(b.date) <= now()[:10],
                "检查日期无效",
                422,
            )
            row.update(
                confirmed=True, verified=b.model_dump(mode="json"), confirmed_at=now()
            )
            life.write(c, ep, "hospital_reports", row, rid)
            life.write(
                c,
                ep,
                "clinical_records",
                dict(
                    at=now(),
                    report_id=rid,
                    source="家长核实医院报告",
                    **b.model_dump(mode="json"),
                ),
            )
            values = []
            if str(b.date) == now()[:10]:
                for x in b.rows:
                    key = documents.metric(x.name)
                    if key:
                        unit = x.unit.strip().replace("℃", "°C")
                        if key == "temperature" and unit == "C":
                            unit = "°C"
                        check(
                            unit == safety.UNITS[key]
                            and re.fullmatch(r"\d{1,3}(?:\.\d+)?", x.value)
                            and float(x.value) > 0,
                            f"请核对{x.name}的数值和单位（{safety.UNITS[key]}），无法辨认请移除该项后人工核实",
                            422,
                        )
                        values.append(
                            dict(
                                type=key,
                                unit=unit,
                                value=float(x.value),
                            )
                        )
            life.reevaluate(c, ep, b.current, "确认报告后再评估", values)
            if ep["status"] == "RECOVERY":
                life.task(c, ep, b.advice, source="家长核实医嘱")
            data = life.bundle(c, cid, eid)
        return follow_up(data, session_key)
