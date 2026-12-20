"""Synthetic event contracts, including genuine selection versus fallback."""

import pytest
from test_flow import (
    cleanup_engine as cleanup_engine,
    profile,
    begin,
    msg,
    read,
    flow,
    t,
)
from backend import provider


@pytest.mark.parametrize(
    "text",
    [
        "没有呼吸困难、发紫、抽搐或叫不醒，能喝水",
        "呼吸困难、抽搐、发紫和叫不醒都没有，可以喝水",
        "没出现呼吸困难及发绀、惊厥、意识障碍，喝水正常",
        "呼吸困难，发紫，抽搐，叫不醒都没有，饮水正常",
    ],
)
@pytest.mark.usefixtures("resumed_v3")
def test_group_scope(text):
    a = profile()
    s = msg(a, msg(a, begin(a), "咳嗽"), text)
    assert not s["risk"] and s["step"] == "breath"
    assert len(s["screen"]) == 4 and set(s["screen"].values()) == {"否认"}


@pytest.mark.parametrize(
    "text",
    [
        "没有呼吸困难、嘴唇发紫和抽搐，但现在叫不醒",
        "都没有，能喝下。后来出现呼吸困难",
        "没有发热，喘不过来气",
        "不是发热，血氧90%",
        "没有呼吸困难，突然抽搐",
    ],
)
def test_polarity_change(text):
    a = profile()
    s = msg(a, msg(a, begin(a), "咳嗽"), text)
    assert s["risk"] == t.RED and not s["request"]
    assert s["model"]["status"] == "未调用" and s["decisions"][-1]["stop"]


@pytest.mark.usefixtures("resumed_v3")
def test_partial_screen():
    a = profile()
    s = msg(a, msg(a, begin(a), "咳嗽"), "没有呼吸困难，能喝水")
    assert s["step"] == "danger" and not s.get("danger_denied")
    s = msg(a, s, "以上都没有")
    assert s["step"] == "breath"
    s = msg(a, msg(a, begin(a), "咳嗽"), "没有")
    assert s["step"] == "danger" and "能喝下" in s["options"]
    assert msg(a, s, "能喝下")["step"] == "breath"


@pytest.mark.usefixtures("resumed_v3")
def test_recoverable_information_and_report():
    a = profile()
    s = msg(a, begin(a), "安静时呼吸加快，刚测体温36.6℃")
    assert s["resting"] and "呼吸增快" in s["确认"] and not s["valid"]
    assert s["reported"]["temperature"]["quality"] == "unknown"
    s = msg(a, s, "均无，能喝下")
    assert s["step"] == "duration" and not s["report"]
    s = msg(a, s, "昨天开始")
    assert s["plan"] == ["respiratory_rate", "spo2"]
    s = read(a, s, type="respiratory_rate", unit="次/分钟", value=22)
    assert s["request"]["test_id"] == "spo2"
    s = read(a, s, type="spo2", unit="%", value=98)
    assert s["risk"] == t.VISIT and s["report"]["reported_temperature"] == 36.6
    assert [x["revision"] for x in s["decisions"]] == [1, 2, 3, 4, 5]


def test_structured_readings():
    a = profile()
    s = msg(
        a,
        begin(a),
        "没有咳嗽，可能发热，心率96次，血氧98%，呼吸频率22次/分钟，血压100/64，体温36.6°C",
    )
    assert {k: x["value"] for k, x in s["reported"].items()} == dict(
        temperature=36.6,
        heart_rate=96,
        respiratory_rate=22,
        spo2=98,
        systolic=100,
        diastolic=64,
    )
    assert s["assertions"]["咳嗽"] == "否认" and s["assertions"]["发热"] == "未知"
    assert s["assertions"]["腹泻"] == "未提及" and not s["valid"]
    s = msg(a, begin(a), "昨天测体温38.5℃，不确定血氧95%")
    assert not s["reported"] and "发热" in s["确认"]


@pytest.mark.usefixtures("resumed_v3")
def test_clarify_and_refuse():
    a = profile()
    s = msg(a, msg(a, begin(a), "感觉不舒服"), "均无，能喝下")
    assert s["step"] == "clarify" and not s["report"]
    s = msg(a, s, "主要是拉肚子，没有发热")
    assert "消化" in s["topics"] and not s["plan"] and "duration" in s["gaps"]
    s = msg(a, s, "不想继续了")
    assert s["end_reason"] == "用户拒绝继续" and s["risk"] != t.HOME


@pytest.mark.usefixtures("resumed_v3")
def test_eligibility_after_new_information():
    a = profile()
    s = msg(a, msg(a, begin(a), "咳嗽，呼吸平稳，接触乙流"), "均无，能喝下")
    assert "乙流" not in s["plan"] and "duration" in s["gaps"]
    s = msg(a, s, "今天开始")
    assert "乙流" in s["plan"] and "甲流" not in s["plan"]
    s = msg(a, s, "其实没有咳嗽，是腹泻，没发烧")
    assert not s["request"] and not s["plan"] and s["step"] == "hydration"


@pytest.mark.usefixtures("resumed_v3")
def test_invalid_then_continue():
    a = profile()
    s = flow(a, "昨天咳嗽，呼吸如常")
    for retry in [True, False]:
        s = read(
            a, s, type="respiratory_rate", unit="次/分钟", value=22, quality="invalid"
        )
        assert bool(s["retry"]) == retry
    assert s["plan"] == ["spo2"] and not s["valid"]


def test_bp_pair():
    a = profile()
    s = read(
        a,
        begin(a, True),
        type="systolic",
        unit="mmHg",
        value=103,
        metadata={"pair": "yes"},
    )
    assert s["request"]["test_id"] == "diastolic"
    read(a, s, 422, type="diastolic", unit="mmHg", value=109)
    s = read(a, s, type="diastolic", unit="mmHg", value=65)
    assert s["valid"] == {"systolic": 103, "diastolic": 65} and s["report"]


@pytest.mark.parametrize("citation,added", [("HR", True), ("CN", False)])
@pytest.mark.usefixtures("resumed_v3")
def test_optional_action(monkeypatch, citation, added):
    a = profile()

    def propose(s, key):
        return dict(
            status="成功",
            action="test:heart_rate@" + citation,
            proposal=dict(
                symptoms=["发热"],
                ask="none",
                test="heart_rate",
                cite=citation,
                history="无相关",
                focus="复核检测",
                direction="无",
                interpret="需复核",
            ),
        )

    monkeypatch.setattr(provider, "propose", propose)
    s = msg(a, begin(a), "今天发热，体温38.5℃，精神好，喝水正常，尿量正常")
    assert not s["request"] and s["step"] == "danger"
    s = msg(a, s, "均无，能喝下")
    if added:
        assert s["request"]["test_id"] == "heart_rate"
        assert s["decisions"][-1]["actor"] == "模型追加"
    else:
        assert not s["request"] and not s["model"]["accepted"].get("test")


@pytest.mark.usefixtures("resumed_v3")
def test_incremental_screen():
    a = profile()
    s = msg(a, begin(a), "咳嗽，没呼吸困难和发紫")
    s = msg(a, s, "没有意识异常和抽搐，喝水正常")
    assert s["step"] == "breath" and not s["risk"]


def test_gi_shortcut_requires_specific_fact():
    a = profile()
    s = msg(a, msg(a, begin(a), "腹泻或呕吐"), "均无，能喝下")
    s = msg(a, s, s["options"][0])
    assert s["step"] == "clarify" and not s["确认"]
    s = msg(a, s, "呕吐")
    assert "呕吐" in s["确认"] and "腹泻" not in s["确认"] and "duration" in s["gaps"]


@pytest.mark.usefixtures("resumed_v3")
def test_missing_trial_reagent():
    from test_flow import call

    a = profile()
    s = call("/encounters", a, dict(unavailable=t.IVD))
    s = msg(a, msg(a, s, "今天咳嗽，呼吸平稳"), "都没有，能喝下")
    assert s["step"] == "measure" and "exposure" not in s["gaps"]
    assert all(s["excluded"][k] == "设备或试剂不可用" for k in t.IVD)


@pytest.mark.usefixtures("resumed_v3")
def test_new_urgent_finding_supersedes_measurement():
    a = profile()
    s = flow(a, "昨天咳嗽，呼吸正常，接触甲流")
    s = read(a, s, type="respiratory_rate", value=23, unit="次/分钟")
    s = msg(a, s, "现在呼吸困难")
    assert s["risk"] == t.RED and s["report"]["cancelled"] == ["spo2", "甲流"]
    assert s["decisions"][-1]["review"] == "安全转介优先"
