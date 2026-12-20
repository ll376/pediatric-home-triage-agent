"""Closed tool set. Only orchestration code may pass session objects."""

from functools import wraps
from typing import get_type_hints
from inspect import signature
from pydantic import TypeAdapter, create_model
from . import safety, evidence

SCHEMAS = {}


def tool(fn):
    hints = get_type_hints(fn)
    params = {n: (hints[n], ...) for n in signature(fn).parameters if n != "s"}
    model = create_model(
        fn.__name__ + "Input", __config__={"extra": "forbid"}, **params
    )
    output = TypeAdapter(hints["return"])
    SCHEMAS[fn.__name__] = {
        "input": model.model_json_schema(),
        "output": output.json_schema(),
    }

    @wraps(fn)
    def call(s, **kwargs):
        parsed = model.model_validate(kwargs, strict=True)
        s["trace"].append({"revision": s["revision"], "tool": fn.__name__})
        return output.validate_python(fn(s, **dict(parsed)), strict=True)

    return call


@tool
def get_child_profile(s) -> dict:
    return {
        k: s["profile"].get(k) for k in ("nickname", "sex", "birth", "height", "weight")
    }


@tool
def get_health_history(s) -> list[str]:
    return safety.related(s)


@tool
def get_health_baseline(s, previous: list[dict]) -> dict:
    from statistics import median

    latest = sorted(previous, key=lambda x: x["measured_at"], reverse=True)
    return {
        k: {"median": median(vals), "count": len(vals)}
        for k in safety.UNITS
        if (
            vals := [
                x["value"]
                for x in latest
                if x.get("healthy_confirmed") is True
                and x["type"] == k
                and x["quality"] == "valid"
            ][:10]
        )
    }


@tool
def check_red_flags(s, text: str) -> tuple[str, str, str] | None:
    return safety.check_red_flags(s, text)


@tool
def extract_medical_facts(s, text: str) -> dict:
    safety.extract_medical_facts(s, text)
    return s["facts"]


@tool
def search_medical_evidence(s, terms: list[str], required: list[str]) -> list[dict]:
    hits = evidence.search(terms, s["months"])
    if not hits:
        return []

    def applies(row):
        return (
            evidence.active(row)
            and row["min_month"] <= s["months"] < row["max_exclusive"]
            and (row["id"] != "NEO" or 0 <= s["days"] < 60)
        )

    matched = {}
    for key in required:
        row = evidence.BY_ID.get(key)
        if row and applies(row):
            matched[key] = row
    for row in hits:
        if not applies(row):
            continue
        if row["id"] in matched and row["body"] != matched[row["id"]]["body"]:
            s["flags"].append("医学证据冲突")
            return []
        if len(matched) < 16:
            matched.setdefault(row["id"], row)
    return list(matched.values())


@tool
def interpret_test_result(s, reading: dict) -> dict:
    return safety.interpret_test_result(reading)


@tool
def read_device_measurement(s, reading: dict) -> dict:
    s["measurements"].append(reading)
    return reading


@tool
def record_ivd_result(s, reading: dict) -> dict:
    if reading["type"] not in safety.IVD:
        raise ValueError()
    s["measurements"].append(reading)
    return reading


@tool
def validate_measurement(s, reading: dict) -> bool:
    return (
        reading["quality"] == "valid"
        and reading["unit"] == safety.UNITS.get(reading["type"], "定性")
        and reading["value"] not in ("无效", "未测", "未检测")
    )


@tool
def recommend_department(s) -> str:
    if s["risk"] == safety.RED:
        return "急诊科"
    if s["days"] < 28:
        return "新生儿科或儿科急诊"
    if "呼吸" in s["topics"]:
        return "儿科或儿童呼吸科"
    if "消化" in s["topics"]:
        return "儿科或儿童消化科"
    return "儿科"
