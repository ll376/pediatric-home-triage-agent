from test_flow import begin, call, msg, profile, t, today, read
from backend import safety
import pytest
from datetime import date


@pytest.mark.parametrize(
    "text",
    [
        "没有呼吸困难",
        "没有抽搐，也没有发紫",
        "我不知道什么算呼吸困难",
        "以前抽搐过，现在没有",
        "我没有说他喝不下水",
        "孩子没有叫不醒，就是有点困",
        "我担心会不会出现呼吸困难",
        "如果出现抽搐怎么办？",
        "同学呼吸困难，孩子咳嗽",
        "孩子呼吸正常，妈妈抽搐过",
        "孩子没有呼吸困难、没有发紫、没有抽搐，可以喝水",
    ],
)
def test_scope(text):
    assert not safety.check_red_flags({"step": "chief", "months": 100}, text)


@pytest.mark.parametrize(
    "text",
    [
        "虽然没有发烧，但呼吸明显费力",
        "孩子没有发烧，但是现在呼吸非常费力",
        "同学感冒，孩子突然抽搐",
        "孩子喝水正常，刚才叫不醒",
        "我担心他，现在嘴唇发紫",
    ],
)
def test_stop(text):
    a = profile()
    s = msg(a, begin(a), text)
    assert s["risk"] == t.RED and not s["plan"]
    assert msg(a, s, "现在只有咳嗽")["risk"] == t.RED


def test_school():
    a = profile(4200)
    s = msg(a, begin(a), "孩子最近一直咳嗽")
    assert "奶" not in s["prompt"] and s["step"] == "breath"
    assert not s["plan"]
    s = msg(a, s, "呼吸如常")
    assert "抽搐" not in s["answers"] and not s.get("danger_denied")
    assert s["step"] != "breath"


def test_gap():
    a = profile(4000)
    s = msg(a, begin(a), "咳嗽两天，呼吸正常，精神很好，没有发烧，刚测体温36.6℃。")
    assert not set(s["candidates"]) & {
        "danger",
        "fever",
        "duration",
        "activity",
        "breath",
    }
    assert s["reported_temperature"] == 36.6 and not s["plan"]
    assert msg(a, begin(a), "今天一直肚子疼")["step"] == "location"
    s = msg(a, begin(a), "孩子拉肚子三次，没有呕吐")
    assert "呕吐" in s["否认"] and "腹泻" in s["确认"] and s["step"] == "hydration"


def test_correct():
    a = profile(4000)
    s = msg(a, begin(a), "刚测体温39.5℃")
    s = msg(a, s, "我说错了，刚刚测的是37.5度")
    assert s["reported_temperature"] == 37.5 and s["corrections"]
    assert "发热" not in s["确认"]


def test_other():
    a = profile(4000)
    s = msg(a, begin(a), "不是孩子发烧，是同班同学。")
    assert "发热" not in s["确认"]
    s = msg(a, begin(a), "我不知道孩子呼吸算不算正常")
    assert not s["answers"].get("breath") and s["step"] == "breath"
    s = msg(a, begin(a), "以前抽搐过，现在没有。")
    assert s["safety_state"]["seizure"]["status"] == "RESOLVED"
