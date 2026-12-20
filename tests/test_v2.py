"""Synthetic engineering expectations only. No clinical ground truth."""

from test_flow import (
    cleanup_engine as cleanup_engine,  # expose the autouse fixture for standalone runs
    profile,
    begin,
    flow,
    msg,
    read,
    call,
    t,
    CN,
    datetime,
)
from backend import provider, evidence, planner, tools
import pytest
import uuid
import json
import threading
from concurrent.futures import ThreadPoolExecutor


@pytest.mark.parametrize(
    "phrase",
    [
        "完全喝不下",
        "发绀",
        "意识丧失",
        "脖子硬",
        "没反应",
        "不省人事",
        "呼吸停止",
        "呼吸不顺",
        "口周青紫",
        "怎么叫都不醒",
        "水也喝不下",
        "喝奶全吐",
        "喘不上气",
        "呼吸很困难",
        "按压不退色",
        "喂什么都吐",
        "喝水就吐",
        "不能吃奶",
        "没有呼吸",
        "鼻扇",
        "叫不起来",
        "不能唤醒",
        "无法进水",
        "胸口凹陷",
        "四肢冰凉",
        "意识模糊",
        "呼吸费力",
        "呕血",
        "脸发青",
        "呼吸微弱",
        "抽筋",
        "喝啥吐啥",
        "惊厥",
        "人事不省",
        "拒奶",
        "呼吸暂停",
        "晕倒了",
        "晕厥",
        "突然倒地不起",
        "叫不应",
        "意识不清",
        "喘不过来气",
        "喘得厉害",
    ],
)
def test_interrupt_after_normal(phrase):
    a = profile()
    s = read(a, msg(a,begin(a),"昨天安静时呼吸加快，精神正常，无发热"), type="spo2", unit="%", value=99)
    assert s["step"] == "measure"
    r = msg(a, s, phrase)
    assert (
        r["risk"] == t.RED
        and not r["plan"]
        and r["report"]["decision_refs"] == ["CN"]
        and "120" in r["report"]["next"]
    )


@pytest.mark.parametrize(
    "days,kind,value,risk,ref",
    [
        (3, "temperature", 38, t.RED, "F3"),
        (55, "temperature", 38.2, t.RED, "F3"),
        (97, "temperature", 39, t.VISIT, "F6"),
        (150, "temperature", 38.9, t.UNKNOWN, "NG143"),
        (365, "temperature", 40.2, t.VISIT, "AAP"),
        (2200, "temperature", 38.3, t.UNKNOWN, "CN"),
        (130, "heart_rate", 161, t.VISIT, "HR"),
        (560, "heart_rate", 151, t.VISIT, "HR"),
        (810, "heart_rate", 141, t.VISIT, "HR"),
        (1340, "heart_rate", 139, t.UNKNOWN, "VITAL"),
        (2000, "heart_rate", 130, t.VISIT, "SCHOOL"),
        (2400, "heart_rate", 120, t.VISIT, "SCHOOL"),
        (3710, "heart_rate", 115, t.VISIT, "SCHOOL"),
        (3410, "heart_rate", 59, t.VISIT, "SCHOOL"),
        (1880, "respiratory_rate", 29, t.VISIT, "SCHOOL"),
        (2430, "respiratory_rate", 27, t.VISIT, "SCHOOL"),
        (3410, "respiratory_rate", 25, t.VISIT, "SCHOOL"),
        (1234, "spo2", 95, t.VISIT, "LUNG"),
        (500, "spo2", 91, t.RED, "NG9"),
        (4000, "spo2", 90, t.RED, "SEPSIS"),
        (4500, "systolic", 90, t.RED, "SBP"),
        (1300, "systolic", 90, t.UNKNOWN, "SEPSIS"),
        (4000, "diastolic", 60, t.UNKNOWN, "SEPSIS"),
    ],
)
def test_age_scoped_readings(days, kind, value, risk, ref):
    a = profile(days)
    r = read(a, begin(a, True), type=kind, value=value, unit=t.UNITS[kind])
    assert r["risk"] == risk and r["interpretations"][-1]["ref"] == ref
    assert ref in {x["id"] for x in r["refs"]}
    assert all(x["min_month"] <= r["months"] < x["max_exclusive"] for x in r["refs"])


@pytest.mark.parametrize(
    "chief,present,absent",
    [
        ("昨天发烧，没有咳嗽", "发热", "咳嗽"),
        ("不是发热，其实是肚子疼", "腹痛", "发热"),
        ("没吐了，没有发热，咳嗽", "咳嗽", "发热"),
        ("没有腹泻，喉咙痛", "咽痛", "腹泻"),
        ("没有鼻塞，拉肚子", "腹泻", "鼻塞"),
        ("没有咽痛，有喘鸣", "喘息", "咽痛"),
        ("无腹痛，吐了", "呕吐", "腹痛"),
        ("没有咳嗽，小便疼", "尿痛", "咳嗽"),
        ("没有咳嗽，后来咳了，没有腹痛", "咳嗽", "腹痛"),
        ("没有发热，现在发热，没有鼻塞", "发热", "鼻塞"),
    ],
)
def test_natural(chief, present, absent):
    a = profile()
    r = msg(a, begin(a), chief)
    assert present in r["确认"] and absent in r["否认"] and not r["risk"]


@pytest.mark.parametrize(
    "danger",
    [
        "均无，能喝下",
        "都没有，能正常喝水",
        "没有这些情况，喝水正常",
        "没有上述情况，可以喝水",
        "都没出现，饮水正常",
    ],
)
@pytest.mark.usefixtures("resumed_v3")
def test_synonym(danger):
    a = profile()
    s = msg(a, msg(a, begin(a), "今天咳嗽，呼吸平稳"), danger)
    assert (
        s["answers"]["danger"] == "均无，能喝下"
        and s["plan"] == ["respiratory_rate", "spo2"]
        and s["step"] == "exposure"
    )
    s = msg(a, s, "没有接触")
    assert s["step"] == "measure" and s["plan"] == ["respiratory_rate", "spo2"]


@pytest.mark.parametrize("kind", t.IVD)
@pytest.mark.parametrize("result", ["阳性", "阴性", "无效", "未测"])
@pytest.mark.usefixtures("resumed_v3")
def test_kit(kind, result):
    a = profile()
    s = flow(a, "昨天咳嗽，呼吸正常，同班接触" + kind)
    for k, v in [("respiratory_rate", 24), ("spo2", 97)]:
        s = read(a, s, type=k, value=v, unit=t.UNITS[k])
    assert s["request"]["test_id"] == kind and s["plan"] == [kind]
    kw = dict(
        type=kind, device_id="sim-ivd", unit="定性", metadata=planner.KIT, value=result
    )
    r = read(a, s, **kw)
    if result in ["无效", "未测"]:
        assert r["retry"] == kind and kind not in r["valid"]
        r = read(a, r, **kw)
    assert r["risk"] == (t.VISIT if result == "阳性" else t.UNKNOWN)
    assert (
        r["report"]["measurements"][-1]["metadata"] == planner.KIT
        and "阴性" in r["report"]["against"]
    )


@pytest.mark.parametrize(
    "chief",
    [
        "昨天腹泻，接触甲流",
        "咳嗽一周，接触甲流",
        "咳嗽，呼吸正常",
        "今天发热，接触甲流",
        "今天咳嗽，没接触过甲流",
        "昨天咳嗽，不确定同班有没有甲流",
        "昨天咳嗽，否认接触新冠",
    ],
)
@pytest.mark.usefixtures("resumed_v3")
def test_no_routine_kit(chief):
    a = profile()
    r = flow(a, chief)
    assert not set(t.IVD) & set(r["plan"])


@pytest.mark.usefixtures("resumed_v3")
def test_availability():
    a = profile()
    s = call("/encounters", a, dict(unavailable=["甲流", "spo2"]))
    s = msg(a, msg(a, s, "昨天咳嗽，呼吸正常，接触甲流"), "均无，能喝下")
    assert s["plan"] == ["respiratory_rate"]
    assert s["excluded"]["甲流"] == "设备或试剂不可用"
    assert read(a, s, type="respiratory_rate", value=24, unit="次/分钟")["report"]


@pytest.mark.usefixtures("resumed_v3")
def test_correct_and_replan():
    a = profile()
    s = flow(a, "今天咳嗽，呼吸正常")
    r = msg(a, s, "说错了，没有咳嗽，是腹泻")
    assert (
        r["step"] == "hydration"
        and r["plan"] == []
        and "fever" in r["candidates"]
        and not r["request"]
        and "咳嗽" in r["否认"]
    )


@pytest.mark.usefixtures("resumed_v3")
def test_interleave():
    a = profile()
    s = flow(a, "发热伴咳嗽")
    assert (
        s["step"] == "measure"
        and s["plan"][0] == "temperature"
        and "heart_rate" not in s["plan"]
    )
    r = read(a, s)
    assert (
        r["step"] == "breath"
        and "heart_rate" in r["plan"]
        and "temperature" not in r["plan"]
    )


@pytest.mark.parametrize("value", [38, 38.2, 38.6, 39.1])
@pytest.mark.usefixtures("resumed_v3")
def test_no_fixture(value):
    a = profile()
    r = read(a, flow(a, "今天发烧，精神好，喝水正常，尿量正常"), value=value)
    assert r["risk"] == t.HOME and set(r["report"]["decision_refs"]) == {
        "NG143",
        "CARE",
        "AAP",
    }


def test_history_counterfactual():
    a = profile()
    chief = "今天鼻塞"
    first = flow(a, chief)
    for kind in ["vaccinations", "allergies", "conditions"]:
        call(
            "/records/" + kind,
            a,
            dict(text="疫苗接种记录", at=datetime.now(CN).isoformat()),
        )
    second = flow(a, chief)
    assert (first["risk"], first["plan"]) == (second["risk"], second["plan"])
    call("/records/conditions", a, dict(text="哮喘", at=datetime.now(CN).isoformat()))
    assert flow(a, chief)["plan"] == ["respiratory_rate", "spo2"]


def test_conflicting_sources(monkeypatch):
    monkeypatch.setattr(
        evidence, "search", lambda *args: [dict(evidence.BY_ID["CN"], body="互相矛盾")]
    )
    a = profile()
    r = flow(a, "昨天发热")
    assert r["risk"] == t.UNKNOWN and "医学证据冲突" in r["flags"] and not r["refs"]


def test_stale_inference(monkeypatch):
    entered, release = threading.Event(), threading.Event()

    def blocked(s, key):
        entered.set()
        release.wait(5)
        return {"status": "迟到"}

    monkeypatch.setattr(provider, "propose", blocked)
    a = profile()
    s = begin(a)
    with ThreadPoolExecutor(1) as p:
        f = p.submit(msg, a, s, "咳嗽")
        assert entered.wait(4)
        try:
            assert msg(a, s, "叫不醒")["risk"] == t.RED
        finally:
            release.set()
        result = f.result()
        assert result["risk"] == t.RED and result["model"]["status"] == "未调用"


def test_cloud_guard(monkeypatch):
    a = {"X-Model-Session": str(uuid.uuid4())}
    secret = "test-only-" + uuid.uuid4().hex
    cfg = dict(provider="openai", name="example", key=secret, base="http://127.0.0.1")
    call("/model", a, cfg, "PUT", 422)
    cfg["base"] = provider.BASE["openai"]
    monkeypatch.setattr(
        provider, "request", lambda *args: {"data": [{"id": "example"}]}
    )
    assert secret not in json.dumps(call("/model", a, cfg, "PUT"))
    assert not call("/model", {"X-Model-Session": str(uuid.uuid4())})["has_key"]
    assert "未授权" in call("/model/probe", a, {})["status"]
    call("/model", a, dict(**cfg, consent=True, rate=100, budget=0.00001), "PUT")
    assert "预算不足" in call("/model/probe", a, {})["status"]
    call("/model", a, method="DELETE")
    assert not call("/model", a)["has_key"]


def test_registry():
    r = call("/knowledge?q=RSV&months=30")
    assert r["ready"] and len(r["tools"]) == 19 and len(r["tests"]) == 20
    assert {"adeno", "rota"} <= r["tests"].keys() and not r["tests"]["adeno"][
        "available"
    ]
    assert all(not v["home"] and v["review"] for v in r["tests"].values())
    assert {"KIT", "RSV"} <= {x["id"] for x in r["hits"]}
    assert "KIT" not in {x["id"] for x in call("/knowledge?q=RSV&months=3")["hits"]}
    assert len(tools.SCHEMAS) == 19


def test_device_contract(monkeypatch):
    from backend.adapter import bridges, Capabilities

    class Lab:
        capabilities = Capabilities(
            id="hw-test",
            name="合成适配器测试",
            min_month=24,
            max_exclusive=100,
            types=("temperature",),
        )

        def online(self):
            return True

        def verify(self, reading, proof):
            return proof == "synthetic-proof" and reading["method"] == "合成测试"

    monkeypatch.setattr(bridges, "items", {})
    bridges.register(Lab())
    a = profile()
    s = begin(a, True)
    read(a, s, 409, device_id="hw-test", source="device")
    r = read(
        {**a, "X-Device-Proof": "synthetic-proof"},
        s,
        device_id="hw-test",
        source="device",
    )
    assert r["report"]["measurements"][0]["source"] == "device"
    assert "synthetic-proof" not in str(r) and r["risk"] != t.HOME


@pytest.mark.usefixtures("resumed_v3")
def test_suggestion_confirmation(monkeypatch):
    def extra(s, key):
        return {
            "status": "成功",
            "proposal": dict(
                symptoms=["发热", "腹泻"],
                cite="CN",
                ask="duration",
                history="无相关",
                test="RSV",
                interpret="信息不足",
                direction="不确定",
                focus="补充信息",
            ),
        }

    monkeypatch.setattr(provider, "propose", extra)
    a = profile()
    s = msg(a, msg(a, begin(a), "发热"), "均无，能喝下")
    assert s["step"] == "confirm" and "腹泻" not in s["确认"] and "RSV" not in s["plan"]
    s = msg(a, s, "没有腹泻")
    assert "腹泻" in s["否认"] and "消化" not in s["topics"] and s["step"] == "duration"


def test_summary_in_request(monkeypatch):
    captured = {}

    def capture(cfg, path, body):
        captured.update(body)
        raise ValueError()

    monkeypatch.setattr(provider, "request", capture)
    monkeypatch.setattr(provider, "local_disabled", lambda cfg: False)
    a = profile()
    r = msg(a, begin(a), "今天咳嗽，接触RSV")
    assert "不可用" in r["model"]["status"]
    context = json.loads(captured["messages"][1]["content"])
    assert context["医学依据"]["RSV_TEXT"] == evidence.BY_ID["RSV_TEXT"]["body"]
    assert context["医学依据"]["AIR"] == evidence.BY_ID["AIR"]["body"]


def test_cloud_minimization(monkeypatch):
    payload = {}

    def capture(cfg, path, body=None):
        if path == "/models":
            return {"data": [{"id": "model"}]}
        payload.update(body)
        raise ValueError()

    monkeypatch.setattr(provider, "request", capture)
    a = {**profile(), "X-Model-Session": str(uuid.uuid4())}
    call(
        "/model",
        a,
        dict(
            provider="openai",
            name="model",
            key="not-a-live-key",
            base=provider.BASE["openai"],
            consent=True,
            budget=50,
            rate=1,
        ),
        "PUT",
    )
    call(
        "/records/conditions",
        a,
        dict(text="哮喘，仅供本机查看", at=datetime.now(CN).isoformat()),
    )
    msg(a, begin(a), "合成机密，今天咳嗽")
    data = json.dumps(payload, ensure_ascii=False)
    assert "咳嗽" in data and all(
        k not in data
        for k in ["合成机密", "仅供本机查看", "not-a-live-key", a["X-Child-ID"]]
    )
    call("/model", a, method="DELETE")


@pytest.mark.parametrize(
    "phrase",
    [
        "嘴唇变成蓝色",
        "喘不上来气",
        "喘不过来",
        "水完全咽不下去",
        "怎么喊也不醒",
        "突然没了意识",
        "喝水全都吐出来了",
        "已经不呼吸了",
        "抽搐过，现在正常了",
        "今天没有咳嗽，但刚刚晕过去了",
    ],
)
def test_additional_interruption(phrase):
    a = profile()
    r = msg(a, begin(a), phrase)
    assert r["risk"] == t.RED and not r["plan"] and not r["audit"]


@pytest.mark.usefixtures("resumed_v3")
def test_report_excludes_completed_measurement_from_missing():
    a = profile()
    r = read(a, flow(a, "咳嗽"), type="spo2", value=90, unit="%")
    assert r["risk"] == t.RED and "spo2" not in r["report"]["unknown"]
    assert r["report"]["cancelled"] == ["respiratory_rate"]


def test_typed_fever_not_a_sensor_or_overridden_by_demo():
    a = profile()
    r = msg(a, begin(a), "孩子今天发烧，刚刚体温40.5度")
    assert r["risk"] == t.VISIT and r["report"]["decision_refs"] == ["AAP"]
    assert not r["measurements"] and r["reported_temperature"] == 40.5


def test_fever_duration_correction():
    a = profile()
    s = msg(a, begin(a), "今天发烧")
    r = msg(a, s, "都没有，能喝水。刚刚说错了，已经发热五天")
    assert r["risk"] == t.VISIT and r["answers"]["duration"] == "五天"


@pytest.mark.usefixtures("resumed_v3")
def test_unknown_danger_does_not_wait_for_model(monkeypatch):
    a = profile()
    s = msg(a, begin(a), "今天发热")

    def disallowed(*args):
        raise AssertionError("must not wait for a model")

    monkeypatch.setattr(provider, "propose", disallowed)
    assert msg(a, s, "不确定")["risk"] == t.UNKNOWN


def test_multi_negation_and_correction():
    a = profile()
    s = msg(a, begin(a), "今天没有咳嗽、发烧和腹痛，只有腹泻")
    assert set(s["否认"]) == {"咳嗽", "发热", "腹痛"} and s["确认"] == ["腹泻"]
    s = msg(a, s, "均无，能喝下。说错了，其实发烧了")
    assert "发热" in s["确认"] and "发热" not in s["否认"]


@pytest.mark.usefixtures("resumed_v3")
def test_post_report_calls_do_not_resubmit(monkeypatch):
    a = profile()
    s = read(a, flow(a, "今天发热"))
    assert s["risk"] == t.HOME

    def disallowed(*args):
        raise AssertionError("no model resubmission")

    monkeypatch.setattr(provider, "propose", disallowed)
    assert msg(a, s, "收到")["revision"] == s["revision"]
    assert msg(a, s, "现在叫不醒")["risk"] == t.RED


def test_neonatal_age_exact_day():
    from datetime import date
    from backend import triage

    for birth, day, expected in [
        ("2026-01-01", "2026-03-01", True),
        ("2026-07-01", "2026-08-30", False),
    ]:
        s = triage.start("test", "test", birth, date.fromisoformat(day), False, {})
        triage.message(s, "今天鼻塞")
        assert ("NEO" in {x["id"] for x in s["refs"]}) is expected


def test_ambiguous_exposure_is_not_a_recommendation():
    a = profile()
    r = flow(a, "今天咳嗽，接触过甲流，后来核实并没有接触过甲流")
    assert "甲流" not in r["plan"]


def test_no_disclosure_when_browser_fails(monkeypatch, caplog):
    import run_server

    def blocked(_):
        raise OSError("private-internal-error")

    monkeypatch.setattr(run_server.webbrowser, "open", blocked)
    run_server.open_browser()
    assert "private-internal-error" not in caplog.text
