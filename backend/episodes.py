"""A health episode uses the encounter ID throughout. Child scope is mandatory."""

import re
from datetime import datetime, timezone, timedelta
from uuid import uuid4
from fastapi import HTTPException
from . import storage as db, safety, evidence

CN = timezone(timedelta(hours=8))


def now():
    return datetime.now(CN).isoformat()


def check(ok, detail="未找到健康事件", code=404):
    if not ok:
        raise HTTPException(code, detail)


def get(c, table, cid, key):
    if table == "children":
        check(key == cid)
    result = db.rows(c, table, None if table == "children" else cid, key)
    check(result)
    return result[0]


def related(c, table, cid, eid):
    return [x for x in db.rows(c, table, cid) if x.get("episode_id") == eid]


def write(c, ep, table, values, key=None):
    rid = key or str(uuid4())
    row = {**values, "id": rid, "child_id": ep["child_id"], "episode_id": ep["id"]}
    if table == "medical_evidence":
        row["code"] = values["id"]
    db.put(c, table, rid, row, ep["child_id"])
    return row


def profile(c, person):
    cid = person["id"]
    rows = db.rows(c, "health_profiles", cid, cid)
    db.put(
        c,
        "health_profiles",
        cid,
        dict(
            child_id=cid, profile=person, archives=rows[0]["archives"] if rows else []
        ),
        cid,
    )


def audit(c, ep, kind, payload, status=None):
    old = ep["status"]
    ep.update(updated=now(), status=status or old, sequence=ep["sequence"] + 1)
    write(
        c,
        ep,
        "audit_logs",
        dict(
            sequence=ep["sequence"],
            at=ep["updated"],
            before=old,
            after=ep["status"],
            kind=kind,
            **payload,
        ),
    )
    db.put(c, "health_episodes", ep["id"], ep, ep["child_id"])


def create(c, s):
    if s["single"]:
        return
    ep = dict(
        id=s["id"],
        child_id=s["child_id"],
        status="CREATED",
        sequence=0,
        created=now(),
        entry=s.get("entry", "description"),
        title="本次不适",
        risk="",
        note="",
        revision=0,
    )
    audit(
        c,
        ep,
        "新建事件",
        dict(entry=ep["entry"]),
        "TESTING" if s.get("free_measure") else "ASSESSING",
    )


def fact_rows(s, stamp):
    event = s.get("last_event") or {}
    rows = []
    raw = s.get("event_text") or ""

    def add(
        name,
        value,
        status="PRESENT",
        source="家长描述",
        confidence="原话匹配",
        original=None,
    ):
        rows.append(
            dict(
                name=name,
                value=value,
                status=status,
                source=source,
                at=stamp,
                confidence=confidence,
                original=original or raw,
            )
        )

    states = {
        "确认": "PRESENT",
        "否认": "ABSENT",
        "未知": "UNCERTAIN",
        "未提及": "NOT_MENTIONED",
    }
    for x in event.get("mentions", []):
        add(
            x["span"] if x["concept"] in ("危险", "警示") else x["concept"],
            x["span"],
            states[x["status"]],
        )
    if raw:
        for k, regex in {
            "病程/发病时间": r"(昨天|前天|今天|昨晚|刚才|[一二两三四五六七八九十\d]+(?:个小时|小时|天|日|周))",
            "严重程度": r"(轻微|有点|明显|剧烈|严重|很厉害|不严重)",
            "症状变化": r"(好转|加重|变差|改善|减轻|反复|持续|复发|恢复)",
            "病史": r"(?:病史|以前有|患有|既往)([^，,。；]{1,40})",
            "过敏史": r"([^，,。；]{0,24}过敏[^，,。；]{0,24})",
            "用药": r"((?:正在服用|吃了|服了|用药|服用)[^，,。；]{1,30})",
            "接触史": r"([^，,。；]{0,15}(?:同班|家里|接触|同住)[^，,。；]{0,20})",
            "饮水": r"((?:可以|能|正常|可以正常|能正常)?喝水(?:正常|没问题)?|能喝下|饮水正常|喝不下)",
            "静息状态": r"(安静|静息|平静|睡着|休息)",
            "抗原自述": r"((?:甲流|乙流|RSV|新冠)(?:抗原|检测|结果|是|为|呈|弱)*(?:阳性|阴性|无效))",
        }.items():
            for m in re.finditer(regex, raw):
                context = raw[max(0, m.start() - 5) : m.end()]
                state = (
                    "UNCERTAIN"
                    if re.search(
                        "可能|不确定|不清楚|不知道|无效|有没有|说不准", context
                    )
                    else "ABSENT"
                    if re.search(
                        "不伴|否认|没有|未曾|未见|没接触|没吃|无过敏|不严重|未服",
                        context,
                    )
                    else "PRESENT"
                )
                add(k, m.group(), state)
    for r in event.get("readings", []):
        add(
            r["type"],
            r,
            "MEASURED" if r["status"] == "确认" else "UNCERTAIN",
            "家长报告",
            "未经设备核实",
        )
    if event.get("reading"):
        x = s["measurements"][-1]
        add(
            x["type"],
            x,
            "MEASURED" if x["quality"] == "valid" else "UNCERTAIN",
            x["source"],
            x["quality"],
            x,
        )
    for k in s.get("suspected", []):
        add(k, k, "UNCERTAIN", "模型候选", "待家长确认", raw or "结合已有对话")
    return rows


def action_details(s):
    a = s.get("model", {}).get("accepted", {})
    request = s.get("request") or {}
    k = request.get("test_id")
    task = next((x for x in s.get("tasks", []) if x["test_id"] == k), {})
    action = (
        "EMERGENCY"
        if s["risk"] == safety.RED
        else "REFER"
        if s["risk"] == safety.VISIT
        else "REPORT"
        if s["report"]
        else "IVD"
        if k in safety.IVD
        else "MEASURE"
        if s["step"] == "measure"
        else "ASK"
    )
    refs = [x["id"] for x in s["refs"]]
    cite = s["model"].get("proposal", {}).get("cite")
    card = s.get("question_cards", {}).get(s["step"], {})
    basis = (
        s["decision_refs"]
        or card.get("evidence_ids")
        or task.get("references")
        or ([cite] if cite in refs else refs[:2])
    )
    missing = s.get("gaps", []) if not s["risk"] else []
    labels = dict(
        danger="危险表现与饮水能力",
        duration="起病时间",
        exposure="接触情况",
        activity="精神状态",
        location="疼痛位置",
        pattern="咳嗽特点",
        urine="尿量",
        blood="大便带血",
        character="症状变化",
        breath="静息呼吸",
        hydration="脱水相关表现",
        fever="发热情况",
        clarify="具体不适",
        confirm="候选症状",
    )
    purpose = labels.get(s["step"], "本轮信息")
    return dict(
        action=action,
        actor=a.get("mode") or ("模型选问" if a.get("ask") else "规则审核"),
        reason=s["reason"]
        or task.get("why")
        or card.get("purpose")
        or "需要核实" + purpose,
        evidence=[x for x in basis if x in refs],
        missing=missing,
        benefit=task.get("next")
        or (
            "补全" + purpose + "后重新评估"
            if action == "ASK"
            else "整理就医信息，明确下一步"
        ),
        limits=task.get("applicability") or "仅限合成研究，不能据此排除疾病",
        confirm=action in ("ASK", "IVD", "MEASURE"),
    )


def sync(c, s):
    cid, eid = s["child_id"], s["id"]
    rows = db.rows(c, "health_episodes", cid, eid)
    if not rows or not s["decisions"]:
        return
    ep = rows[0]
    event = s["decisions"][-1]
    if event["revision"] != s["revision"] or ep["revision"] >= s["revision"]:
        return
    stamp = now()
    key = eid + "-" + str(s["revision"])
    facts = fact_rows(s, stamp)
    s["action_card"] = action_details(s)
    s.setdefault("timeline", []).append(
        dict(at=stamp, revision=s["revision"], facts=facts, action=s["action_card"])
    )
    ep.update(
        revision=s["revision"],
        risk=s["risk"],
        title="、".join(s["确认"][:3]) or "、".join(s["topics"]) or "健康观察",
        duration=s["answers"].get("duration", "未明确"),
        latest=s["action_card"],
        reported=s.get("reported", {}),
    )
    status = "TESTING" if s["step"] == "measure" else "ASSESSING"
    if s["report"]:
        status = "REFERRED" if s["risk"] != safety.HOME else "RECOVERY"
        ep["referral"] = dict(
            risk=s["risk"],
            reason=s["reason"],
            department=s["report"]["department"],
            urgency=s["report"]["urgency"],
            unknown=s["report"]["unknown"],
            next=s["report"]["next"],
        )
    if s.get("last_event", {}).get("reading"):
        obs = s["measurements"][-1]
        write(
            c,
            ep,
            "ivd_records" if obs["type"] in safety.IVD else "vital_measurements",
            dict(**obs, at=stamp),
            key,
        )
        original = obs
    else:
        original = s.get("event_text", "")
        write(
            c,
            ep,
            "consultation_records",
            dict(
                at=stamp,
                turn=s["turns"][-1] if s["turns"] else {},
                answers=s["answers"],
            ),
            key,
        )
    write(
        c,
        ep,
        "symptom_records",
        dict(
            at=stamp,
            facts=facts,
            state=s.get("assertions", {}),
            unanswered=s.get("gaps", []),
        ),
        key,
    )
    for row in s["refs"]:
        write(c, ep, "medical_evidence", row, eid + "-" + row["id"])
    audit(
        c,
        ep,
        "检测回传" if isinstance(original, dict) else "家长描述",
        dict(
            input=original,
            facts=facts,
            refs=event["evidence"],
            model=s["model"],
            review=event["review"],
            action=s["action_card"],
            result=event["action"],
            stop=event["stop"],
        ),
        status,
    )


def bundle(c, cid, eid):
    ep = get(c, "health_episodes", cid, eid)
    data = {name: related(c, name, cid, eid) for name in db.event_tables[1:]}
    report = db.rows(c, "reports", cid, eid)
    return dict(
        episode=ep,
        profile=get(c, "children", cid, cid),
        report=report[0] if report else None,
        **data,
    )


def reevaluate(c, ep, text, source, values=()):
    """Re-screen only newly confirmed information. Old reports cannot overwrite observations."""
    cid = ep["child_id"]
    person = get(c, "children", cid, cid)
    months, days = safety.age(person["birth"], datetime.now(CN).date())
    check(0 <= months < 156, "超出年龄范围，请转专业人员", 409)
    state = dict(months=months, days=days, step="recovery")
    event = safety.event_for(text)
    flags = safety.check_red_flags(state, text)
    alerts = [flags] if flags else []
    for x in values:
        if x.get("type") in safety.UNITS and x.get("unit") == safety.UNITS[x["type"]]:
            interp = safety.interpret_test_result(
                dict(x, quality="valid", age_months=months)
            )
            if interp["risk"]:
                alerts.append((interp["risk"], interp["text"], interp["ref"]))
    refs = evidence.search(["康复", "复诊", "危险", ep["title"], text[:60]], months)
    if (
        any(
            x["concept"] == "呼吸增快" and x["status"] != "否认"
            for x in event["mentions"]
        )
        or months < 12
        and text
    ):
        alerts.append(
            (safety.VISIT, "当前变化需联系儿科复核，不能等待下一次打卡。", "CN")
        )
    if safety.positive(
        r"(?:发热|发烧|咳嗽).{0,5}(?:复发|又出现|再次加重)|(?:又开始|再次出现)(?:发烧|发热|咳嗽)",
        text,
    ):
        alerts.append(
            (safety.RED, "呼吸道症状好转后重新出现或恶化，需紧急评估。", "RELAPSE")
        )
    if safety.positive("复发|恶化", text):
        alerts.append((safety.VISIT, "症状再次出现或恶化，请现在联系儿科。", "CN"))
    if alerts:
        risk, reason, ref = sorted(alerts, key=lambda x: x[0] != safety.RED)[0]
        if risk == safety.RED:
            reason = "立即拨打 120 或就近急诊，不等待观察或检测。"
        refs = (
            [evidence.BY_ID[ref]] + refs
            if ref in evidence.BY_ID
            and evidence.BY_ID[ref]["min_month"]
            <= months
            < evidence.BY_ID[ref]["max_exclusive"]
            else refs
        )
        ep.update(risk=risk, alert=reason)
        for task in related(c, "followup_tasks", cid, ep["id"]):
            if task["status"] == "active":
                task.update(status="paused")
                write(c, ep, "followup_tasks", task, task["id"])
    else:
        reason = (
            "按已核实的医嘱继续记录，出现变化及时联系儿科。"
            if refs
            else "缺少适龄参考，需向医生核实。"
        )
        ep["alert"] = ""
    refids = []
    for r in refs[:5]:
        if r["id"] not in refids:
            refids.append(r["id"])
            write(c, ep, "medical_evidence", r, ep["id"] + "-" + r["id"])
    card = dict(
        action=("EMERGENCY" if ep["risk"] == safety.RED else "REFER")
        if alerts
        else "FOLLOW_UP",
        actor="安全规则",
        reason=reason,
        evidence=refids,
        missing=[],
        benefit="识别病情变化和需要复诊的情况",
        limits="不能确定康复或更改医嘱",
        confirm=not alerts,
    )
    ep["latest"] = card
    audit(
        c,
        ep,
        source,
        dict(
            input=dict(text=text, values=values),
            facts=event,
            refs=refids,
            model={"status": "未调用，安全与医嘱优先"},
            review="出现异常，停止追踪"
            if alerts
            else "未发现规则命中的新危险，不代表安全",
            action=card,
            result=reason,
        ),
        "REFERRED" if alerts else "RECOVERY",
    )


def task(c, ep, text, due="", source="家长设定"):
    return write(
        c,
        ep,
        "followup_tasks",
        dict(
            text=text, due=due, status="active", notify=False, source=source, at=now()
        ),
    )


def transition(c, cid, eid, b):
    ep = get(c, "health_episodes", cid, eid)
    op = b.op
    status = ep["status"]

    def needs(*states):
        check(status in states, "当前阶段无法执行该操作，请刷新后重试", 409)

    if op == "note":
        ep["note"] = b.text
        audit(c, ep, "修改事件备注", dict(text=b.text))
    elif op == "visited":
        needs("REFERRED", "RECOVERY")
        check(b.confirm, "请先确认已经就医", 422)
        ep.update(visited_at=now(), alert="", tracking_start=now())
        audit(c, ep, "家长确认已就医", {}, "AWAITING_HOSPITAL_REPORT")
    elif op == "recover":
        needs("AWAITING_HOSPITAL_REPORT", "RECOVERY")
        check(b.confirm and b.text, "请确认医生建议或没有纸质报告的情况", 422)
        write(
            c,
            ep,
            "clinical_records",
            dict(at=now(), advice=b.text, source="家长确认的就医记录"),
        )
        reevaluate(c, ep, b.current, "核对就医后现况")
        if ep["status"] == "RECOVERY":
            task(c, ep, b.text, b.due, "已核实医嘱")
    elif op == "track":
        needs("RECOVERY")
        record = b.model_dump(
            exclude={"op", "confirm", "task_id", "task_status", "due"}
        )
        check(any(record.values()), "请填写本次观察", 422)
        row = write(
            c, ep, "recovery_records", dict(at=now(), source="家长随访", **record)
        )
        text = "，".join(v for v in record.values() if v)
        row["readings"] = safety.event_for(text)["readings"]
        write(c, ep, "recovery_records", row, row["id"])
        reevaluate(c, ep, text, "康复打卡")
        if ep["status"] == "RECOVERY":
            fields = {
                "mood": "精神状态",
                "drink": "饮水",
                "urine": "尿量",
                "food": "饮食",
                "sleep": "睡眠",
            }
            gaps = [name for k, name in fields.items() if not row.get(k)]
            ep["followup"] = (
                "下次请补充" + "、".join(gaps[:2])
                if gaps
                else "下次请比较本次症状与上次是否有变化"
            )
            ep["latest"]["missing"] = gaps
            audit(c, ep, "更新追踪重点", dict(result=ep["followup"]))
    elif op == "task":
        needs("RECOVERY")
        if b.task_id:
            row = get(c, "followup_tasks", cid, b.task_id)
            check(row["episode_id"] == eid)
            check(row["status"] != "cancelled", "已取消的任务不可恢复", 409)
            row.update(text=b.text or row["text"], due=b.due, status=b.task_status)
            write(c, ep, "followup_tasks", row, row["id"])
        else:
            check(b.text, "任务不能为空", 422)
            task(c, ep, b.text, b.due)
        audit(c, ep, "家长调整任务", dict(input=b.model_dump()))
    elif op == "complete":
        needs("RECOVERY")
        check(
            b.confirm
            and any(
                rec["at"] > ep.get("tracking_start", "")
                for rec in related(c, "recovery_records", cid, eid)
            ),
            "至少完成一次观察并由家长确认恢复",
            422,
        )
        ep.update(recovered_at=now(), parent_confirmed=True)
        audit(
            c, ep, "家长确认恢复", dict(result="仅为家长记录，非医学结论"), "COMPLETED"
        )
    elif op == "archive":
        needs("COMPLETED")
        check(ep.get("parent_confirmed"))
        for x in related(c, "followup_tasks", cid, eid):
            if x["status"] in ("active", "paused"):
                x["status"] = "closed"
                write(c, ep, "followup_tasks", x, x["id"])
        audit(c, ep, "事件归档", {}, "ARCHIVED")
        p = get(c, "health_profiles", cid, cid)
        p["archives"].append(
            dict(id=eid, title=ep["title"], recovered_at=ep["recovered_at"])
        )
        db.put(c, "health_profiles", cid, p, cid)
        data = bundle(c, cid, eid)
        write(
            c,
            ep,
            "episode_summaries",
            dict(
                onset=ep["duration"],
                started=ep["created"],
                ended=ep["recovered_at"],
                parent_confirmed=True,
                counts={
                    n: len(data[n])
                    for n in db.event_tables[1:]
                    if n != "episode_summaries"
                },
                title=ep["title"],
                at=now(),
            ),
            eid,
        )
    return bundle(c, cid, eid)
