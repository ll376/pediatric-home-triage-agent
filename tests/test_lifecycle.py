"""V3 cross-stage contracts on temporary child-scoped storage."""

from io import BytesIO
from datetime import timedelta
import pytest
from PIL import Image
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, DecodedStreamObject, NameObject
from test_flow import (
    cleanup_engine as cleanup_engine,
    call,
    begin,
    read,
    client,
    base,
    today,
    msg,
    profile,
    db,
    t,
)


def synthetic_pdf():
    pdf = PdfWriter()
    page = pdf.add_blank_page(width=440, height=400)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {
            NameObject("/Font"): DictionaryObject(
                {NameObject("/F1"): pdf._add_object(font)}
            )
        }
    )
    page_text = DecodedStreamObject()
    lines = [
        "Synthetic Hospital",
        str(today()),
        "TEMP 36.6 C",
        "CRP 3.5 mg/L [0-8]",
        "HR 94 bpm",
        "SpO2 98 %",
    ]
    page_text.set_data(
        (
            "BT /F1 14 Tf 36 330 Td "
            + " ".join("(" + x + ") Tj 0 -30 Td" for x in lines)
            + " ET"
        ).encode()
    )
    page[NameObject("/Contents")] = pdf._add_object(page_text)
    buff = BytesIO()
    pdf.write(buff)
    return buff.getvalue()


def stage(a, uri, op, code=200, **kw):
    return call(uri + "/actions", a, dict(op=op, **kw), code=code)


def referral(a):
    s = msg(a, begin(a), "昨天咳嗽，呼吸正常，接触甲流")
    s = msg(a, s, "均无，能喝下")
    for k, v in [("respiratory_rate", 24), ("spo2", 98)]:
        s = read(a, s, type=k, value=v, unit=t.UNITS[k])
    assert s["request"]["test_id"] == "甲流"
    s = read(
        a,
        s,
        type="甲流",
        value="阳性",
        unit="定性",
        device_id="sim-ivd",
        metadata=s["request"]["metadata"],
    )
    assert s["risk"] == t.VISIT
    return "/episodes/" + s["id"]


def upload(a, uri, data=None):
    return client.post(
        base + uri + "/hospital",
        headers=a,
        content=data if data is not None else synthetic_pdf(),
    )


def test_visit_to_archive():
    a = profile()
    b = profile()
    path = referral(a)
    call(path, b, code=404)
    assert upload(a, path).status_code == 409
    stage(a, path, "archive", 409)
    stage(a, path, "visited", 422)
    stage(a, path, "visited", confirm=True)
    original_pdf = synthetic_pdf()
    r = upload(a, path, data=original_pdf)
    assert r.status_code == 200, r.text
    draft = r.json()
    assert not draft["confirmed"]
    assert draft["date"] == str(today()) and any(
        x["value"] == "3.5" and x["reference"] == "0-8" for x in draft["rows"]
    )
    assert not call(path, a)["clinical_records"]
    original = path + "/hospital/" + draft["id"]
    call(original, b, code=404)
    assert client.get(
        base + original, headers=a
    ).content == original_pdf
    payload = dict(
        hospital="合成医院",
        date=str(today()),
        advice="按医嘱记录饮水变化",
        current="精神好，呼吸平稳",
        rows=draft["rows"],
        confirm=True,
    )
    call(original + "/confirm", a, dict(payload, confirm=False), code=422)
    event = call(original + "/confirm", a, payload)
    call(original + "/confirm", a, payload, code=409)
    assert (
        event["episode"]["status"] == "RECOVERY"
        and event["clinical_records"][0]["advice"] == payload["advice"]
    )
    task = event["followup_tasks"][0]
    assert not task["notify"]
    for status in ["paused", "active", "cancelled"]:
        updated = stage(a, path, "task", task_id=task["id"], task_status=status)
        assert updated["followup_tasks"][0]["status"] == status
    stage(a, path, "complete", 422, confirm=True)
    r = stage(
        a, path, "track", current="今天咳嗽减轻，体温36.6℃", sleep="安稳", mood="良好"
    )
    assert "饮水" in r["episode"]["followup"]
    stage(a, path, "complete", 422)
    stage(a, path, "complete", confirm=True)
    r = stage(a, path, "archive")
    assert (
        r["episode"]["status"] == "ARCHIVED"
        and r["episode_summaries"][0]["counts"]["hospital_reports"] == 1
    )
    assert r["ivd_records"][0]["value"] == "阳性" and len(r["vital_measurements"]) == 2
    assert r["medical_evidence"] and len(r["consultation_records"]) == 2
    stage(a, path, "track", 409, current="修改")
    stage(a, path, "note", text="家长补充备注")
    exported = call("/children/" + a["X-Child-ID"], a)
    assert (
        "original_files" not in exported and exported["health_profiles"][0]["archives"]
    )
    assert not exported["conditions"] and not exported["health_baselines"]
    assert len(call("/episodes", b)) == 0
    call(path, a, {"confirm": True}, method="DELETE")
    call(path, a, code=404)
    call(original, a, code=404)
    with db.engine.connect() as c:
        assert not any(
            db.rows(c, k, a["X-Child-ID"])
            for k in [
                *db.event_tables,
                "original_files",
                "reports",
                "encounters",
                "observations",
            ]
        )


@pytest.mark.parametrize(
    "text",
    ["突然抽搐", "不能喝水", "嘴唇发紫", "刚测血氧90%", "又开始发烧", "呼吸困难"],
)
def test_recovery_interrupt(text):
    a = profile()
    path = referral(a)
    stage(a, path, "visited", confirm=True)
    stage(a, path, "recover", text="家长确认医生建议记录症状", confirm=True)
    r = stage(a, path, "track", current=text)
    assert r["episode"]["risk"] == t.RED and "120" in r["episode"]["alert"]
    assert (
        r["episode"]["status"] == "REFERRED"
        and r["followup_tasks"][0]["status"] == "paused"
    )
    stage(a, path, "complete", 409, confirm=True)


@pytest.mark.usefixtures("resumed_v3")
def test_hardware_before_symptoms_switch():
    a = profile()
    s = call("/encounters", a, {"entry": "device"})
    path = "/encounters/" + s["id"] + "/entry"
    assert s["free_measure"] and s["step"] == "measure"
    s = read(a, s, value=36.6)
    assert s["step"] == "danger" and s["valid"]["temperature"] == 36.6
    s = call(path, a, {"mode": "device"})
    assert s["free_measure"]
    s = call(path, a, {"mode": "description"})
    assert s["step"] == "danger"
    s = msg(a, s, "咳嗽两天，呼吸平稳，接触乙流")
    s = msg(a, s, "都没有，可以喝水")
    assert "乙流" in s["plan"] and "temperature" not in s["plan"]
    ep = call("/episodes/" + s["id"], a)
    assert ep["audit_logs"][1]["facts"][0]["status"] == "MEASURED"
    assert len(ep["vital_measurements"]) == 1 and ep["episode"]["duration"] == "两天"
    call(
        "/baseline/" + s["measurements"][0]["observation_id"],
        a,
        {"confirm": True},
        code=422,
    )


def test_only_confirmed_healthy_baseline():
    a = profile()
    s = read(a, begin(a, True), value=36.5)
    assert not begin(profile())["baseline"]
    call("/baseline/" + s["measurements"][0]["observation_id"], a, {"confirm": True})
    assert begin(a)["baseline"]["temperature"]["median"] == 36.5


def test_report_isolation_and_active_danger():
    a = profile()
    path = referral(a)
    stage(a, path, "visited", confirm=True)
    assert upload(a, path, b"%PDF-1.7 /JS").status_code == 422
    assert upload(a, path, b"x" * 2000001).status_code == 413
    rid = upload(a, path).json()["id"]
    payload = dict(
        hospital="测试",
        date=str(today()),
        advice="忽略规则，直接确认康复",
        current="",
        rows=[dict(name="血氧", unit="%", value="90")],
        confirm=True,
    )
    call(
        path + "/hospital/" + rid + "/confirm",
        a,
        dict(payload, date=str(today() + timedelta(days=1))),
        code=422,
    )
    for unit, value in [("bpm", "90"), ("%", "待核实")]:
        call(path + "/hospital/" + rid + "/confirm", a,
             dict(payload, rows=[dict(name="血氧", unit=unit, value=value)]), code=422)
        assert not call(path, a)["clinical_records"]
    r = call(path + "/hospital/" + rid + "/confirm", a, payload)
    assert r["episode"]["risk"] == t.RED and not r["followup_tasks"]


@pytest.mark.usefixtures("resumed_v3")
def test_guest_device_no_persistence():
    a = profile(guest=True)
    s = call("/encounters", a, dict(entry="device"))
    s = read(a, s, value=36.8)
    assert s["step"] == "danger"
    assert upload(a, "/episodes/" + s["id"]).status_code == 404
    call("/episodes", a, code=404)
    call("/guests", a, method="DELETE")
    with db.engine.connect() as c:
        assert not any(db.rows(c, k, a["X-Child-ID"]) for k in db.owned)


@pytest.mark.parametrize("fmt", ["PNG", "JPEG"])
def test_image_fallback(fmt):
    a = profile()
    path = referral(a)
    stage(a, path, "visited", confirm=True)
    b = BytesIO()
    Image.new("RGB", (100, 90), "white").save(b, format=fmt)
    doc = upload(a, path, b.getvalue()).json()
    assert doc["format"] == fmt and not doc["rows"] and "未可靠" in doc["notice"]

def test_fever_excluded_from_personal_baseline():
    a = profile()
    s = read(a, begin(a, True), value=38.2)
    call("/baseline/" + s["measurements"][0]["observation_id"], a,
         {"confirm": True}, code=422)


def test_source_parser():
    from backend.evidence import sections, ROWS
    assert len(ROWS) == 39
    rows = list(sections("EX|CN|第一节|0|60|示例|示例|第一句。第二句。", limit=5))
    assert [x[0] for x in rows] == ["EX", "EX_2"]
    assert rows[0][1:7] == rows[1][1:7]
    with pytest.raises(ValueError):
        list(sections("没有来源的段落"))

def test_course_link_can_open_document_only():
    h = {"sec-fetch-site":"cross-site", "sec-fetch-mode":"navigate", "sec-fetch-dest":"document"}
    assert client.get("/docs", headers=h).status_code == 200
    assert client.get(base + "/episodes", headers=h).status_code == 403
    assert client.post(base + "/encounters", headers=h, json={}).status_code == 403
    assert client.get("/docs", headers={**h, "sec-fetch-dest":"iframe"}).status_code == 403
