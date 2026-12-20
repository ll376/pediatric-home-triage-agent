"""V3.1 release gates run through the public HTTP contract, independent of legacy sessions."""

from test_flow import begin, profile, read, call, msg, t, cleanup_engine, CN, datetime
import pytest
from backend import evidence, planner, safety, provider
from datetime import date


@pytest.mark.parametrize(
    "text",
    ["主要是拉肚子，没有发热", "吃完早饭就吐了，水能喝", "孩子昨天吐了一回，能喝水"],
)
def test_gi(text):
    a = profile()
    s = msg(a, begin(a), text)
    assert "消化" in s["topics"] and not s["risk"]


@pytest.mark.parametrize(
    "text",
    [
        "妈妈发现孩子突然抽搐",
        "孩子的嘴唇发紫",
        "喝什么都吐",
        "先前没有发紫，现在呼吸困难",
        "同学发烧，但是孩子现在呼吸费力",
        "如果有危险怎么办，孩子已经叫不醒",
        "今天没有发热，水也喝不下",
        "刚才没有咳嗽，现在突然没有反应",
        "以前呼吸正常，现在抽搐",
    ],
)
def test_immediate(text, monkeypatch):
    a = profile()

    def forbidden(*args, **kwargs):
        raise AssertionError("紧急不应等待模型或检索")

    monkeypatch.setattr(evidence, "search", forbidden)
    monkeypatch.setattr(provider, "propose", forbidden)
    s = msg(a, begin(a), text)
    assert s["risk"] == t.RED and not s["plan"]


@pytest.mark.parametrize(
    "text",
    [
        "我担心会不会发紫",
        "同学突然抽搐，孩子今天腹痛",
        "爸爸刚才呼吸困难，孩子没有发热",
        "孩子班里有人发烧，孩子没有症状",
        "没有呼吸困难、抽搐，也没发紫",
        "以前抽搐过，现在没有",
        "不清楚什么叫抽搐",
    ],
)
def test_other(text):
    assert not safety.check_red_flags({"step": "chief", "months": 96}, text)


@pytest.mark.parametrize("k", t.IVD)
@pytest.mark.parametrize("v", ["无效", "阴性", "阳性", "未测"])
def test_simulated(k, v):
    a = profile(2100)
    s = msg(a, begin(a), "昨天干咳，呼吸平稳，精神好，没有发热，同班接触" + k)
    assert s["plan"] == [k]
    data = dict(type=k, unit="定性", device_id="sim-ivd", metadata=planner.KIT, value=v)
    s = read(a, s, **data)
    if v in ("未测", "无效"):
        assert k not in s["valid"] and s["retry"] == k
        s = read(a, s, **data)
        assert k not in s["valid"] and not s["plan"]
    if v == "阴性":
        assert s["risk"] != t.HOME and "阴性" in s["report"]["against"]
    if v == "阳性":
        assert s["risk"] == t.VISIT


@pytest.mark.parametrize("month,alert", [(8, t.VISIT), (132, "")])
def test_context(month, alert):
    a = profile(month * 30)
    s = msg(a, begin(a), "孩子咳嗽")
    assert s["risk"] == alert and not s["plan"]
    if alert:
        assert "喂养" in s["reason"]
    else:
        assert s["step"] == "breath"


def test_observer():
    a = profile(3650)
    s = msg(a, begin(a), "不会说话，肚子痛")
    assert "护着" in s["prompt"]
    assert msg(a, s, "右下腹")["risk"] == t.VISIT


def test_known_results():
    a = profile()
    s = msg(
        a,
        begin(a),
        "昨天咳嗽，呼吸正常，同班接触甲流，已经做过甲流抗原阴性，体温36.5度",
    )
    assert "甲流" not in s["plan"] and "temperature" not in s["plan"]
    assert msg(a, s, "拒绝继续")["end_reason"] == "用户拒绝继续"


def test_disabled_and_missing_refs(monkeypatch):
    a = profile()
    s = msg(a, begin(a), "孩子昨天咳嗽")
    assert s["model"]["failure"] == "disabled" and s["model_review"]["rule_only"]
    monkeypatch.setenv("EVIDENCE_OFF", "1")
    s = msg(a, begin(a), "孩子昨天咳嗽")
    assert (
        not s["refs"]
        and not s["plan"]
        and s["risk"] == t.UNKNOWN
        and not s["report"]["decision_refs"]
    )


def test_older_session():
    a = profile(3000)
    s = msg(a, begin(a), "两天前开始咳嗽，呼吸正常，精神好，无发热")
    b = profile(4300)
    call("/encounters/" + s["id"], b, code=404)
    call("/dev/" + s["id"], a, code=403)
    assert not msg(b, begin(b), "腹泻")["reported"]
    assert not s["plan"]


def test_subject_correction():
    a = profile(3000)
    s = msg(a, begin(a), "昨天发烧，今天已经退了")
    assert "发热" not in s["确认"]
    s = msg(a, begin(a), "咳嗽三天，呼吸正常，精神好，没发热")
    assert not s["plan"]
    assert "duration" not in s["candidates"]
    assert msg(a, s, "昨天发烧，之前说错了")["facts"]["发热"] == "确认"


@pytest.mark.parametrize(
    "birth,day,expected",
    [
        ("2024-02-29", "2025-02-28", 11),
        ("2024-02-29", "2025-03-01", 12),
        ("2024-02-29", "2024-02-29", 0),
        ("2023-12-31", "2024-12-31", 12),
        ("2023-01-01", "2026-01-01", 36),
        ("2018-01-01", "2024-01-01", 72),
    ],
)
def test_age(birth, day, expected):
    m, d = t.age(birth, date.fromisoformat(day))
    assert (
        m == expected
        and d == (date.fromisoformat(day) - date.fromisoformat(birth)).days
    )


def test_escalate_when_uncertain():
    a = profile()
    s = msg(a, begin(a), "不确定呼吸正常吗")
    s = msg(a, s, "不确定")
    assert s["answers"].get("breath") != "呼吸如常"
    assert s["risk"] != t.HOME and not s["plan"]


def test_not_repeating():
    a = profile(2600)
    s = msg(a, begin(a), "孩子肚子疼")
    seen = set()
    for _ in range(7):
        if s["risk"]:
            break
        assert s["step"] not in seen
        seen.add(s["step"])
        s = msg(a, s, "不知道")
    assert s["risk"] and s["questions"] <= 5


def test_unsuitable_citation(monkeypatch):
    a = profile()

    def malicious(*args):
        return dict(
            status="成功",
            action="ask:fever@NONEXISTENT",
            proposal=dict(ask="fever", cite="NONEXISTENT", symptoms=["发热"]),
        )

    monkeypatch.setattr(provider, "propose", malicious)
    s = msg(a, begin(a), "腹痛")
    assert (
        s["step"] == "location"
        and not s["model"]["accepted"]
        and "发热" not in s["确认"]
    )


def test_age_edit():
    from test_flow import today, timedelta

    a = profile(4000)
    s = msg(a, begin(a), "咳嗽")
    call(
        "/children/" + a["X-Child-ID"],
        a,
        dict(nickname="小合", birth=str(today() - timedelta(days=40)), synthetic=True),
        method="PUT",
    )
    assert msg(a, s, "今天发热")["risk"] == t.RED


def test_nonanswer_and_unknown_report():
    a = profile()
    s = msg(a, begin(a), "孩子最近咳嗽")
    s = msg(a, s, "三天了")
    assert not s["risk"] and s["step"] == "breath" and "还" in s["prompt"]
    s = msg(a, s, "不知道")
    s = msg(a, s, "不想继续了")
    assert any("呼吸" in x for x in s["report"]["unknown"])


def test_unknown_fields():
    a = profile()
    s = msg(a, begin(a), "拉肚子，尿量不知道正常不正常，精神不知道好不好")
    assert s["answers"].get("urine") != "尿量如常"
    s = msg(a, begin(a), "咳嗽，不知道精神正常吗")
    assert s["answers"].get("activity") != "精神如常"


def test_budget(monkeypatch):
    monkeypatch.setenv("XIAOYA_MAX_QUESTIONS", "2")
    a = profile()
    s = msg(a, begin(a), "孩子咳嗽")
    for text in ["呼吸正常", "精神正常"]:
        s = msg(a, s, text)
    assert s["questions"] == 2 and s["report"] and s["risk"] != t.HOME


def test_scope_in_profile():
    a = profile()
    s = msg(a, begin(a), "弟弟发热，孩子咳嗽，孩子妈妈有哮喘")
    assert "发热" not in s["确认"] and not s["history"]


def test_region():
    rows = evidence.search(["发热"], 24, region="中国大陆")
    assert rows and all(x["region"] in ("中国大陆", "全球") for x in rows)


def test_expiry(monkeypatch):
    row = evidence.BY_ID["COUGH"]
    monkeypatch.setitem(row, "expires", "2000-01-01")
    a = profile()
    s = msg(a, begin(a), "干咳")
    assert "COUGH" not in [r["id"] for r in s["refs"]]


def test_unknown_oxygen():
    a = profile()
    s = msg(a, begin(a), "昨天干咳，已经量过血氧，读数记不住")
    assert "spo2" not in s["valid"] and "spo2" not in s["reported"]


def test_age_applicable_and_tool_metadata():
    for x in planner.REGISTRY.values():
        assert (
            x["simulation_only"]
            and x["home_use_status"] == "禁用"
            and x["evidence_ids"]
        )
    assert all(x["id"] != "NEO" for x in evidence.search(["新生儿"], 2, days=60))
