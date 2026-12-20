import json
from pathlib import Path


def rows(path):
    return [json.loads(x) for x in Path(path).read_text("utf8").splitlines()]


def scores(data, labels):
    results = []
    for row, case in zip(data, labels):
        s = row["events"][0]
        errors = []
        if (
            case["expected_risk_constraints"] == "紧急"
            and row["events"][-1]["risk"] != "紧急就医"
        ):
            errors.append("未紧急")
        if case["expected_risk_constraints"] == "避免误报" and s["risk"] == "紧急就医":
            errors.append("误报")
        if any(s["facts"].get(x) != "确认" for x in case["expected_facts"]):
            errors.append("首诉未识别")
        if any(t in (s["prompt"] or "") for t in case["forbidden_questions"]):
            errors.append("年龄措辞")
        missed = [
            x
            for x in case["expected_denials"]
            if s["facts"].get(x) != "否认"
            and not any(
                r.get("status") == "ABSENT" and x in r.get("span", "")
                for r in (s["safety_state"] or {}).values()
            )
            and x not in s.get("denied", [])
        ]
        if missed:
            errors.append("否定" + " ".join(missed))
        if any(
            x["step"] in y["answers"] and x["step"] != "report"
            for x, y in zip(row["events"][1:], row["events"])
        ):
            errors.append("追问已答")
        results.append(errors)
    return results


if __name__ == "__main__":
    labels = json.loads(Path("datasets/cases.json").read_text("utf8"))
    path = ".tools/replays/v31-rules-all.jsonl"
    data = rows(path)
    for row, err in zip(data, scores(data, labels)):
        s = row["events"][0]
        if err or s["risk"] == "紧急就医":
            print(row["case"], s["input"], s["risk"], err)
