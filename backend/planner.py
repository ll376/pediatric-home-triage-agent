"""Evidence-gated research tasks. No domestic home test is authorized."""

import re
from .tools import tool
from .safety import IVD, UNITS
from .evidence import BY_ID

KIT = dict(
    kit="Flowflex Plus RSV + Flu A/B + COVID Home Test",
    sample="前鼻拭子（模拟）",
    age="≥6月龄，成人代测",
    ifu=BY_ID["KIT"]["url"],
)
REGISTRY = {}


def register(code, name, en, device, sample, indication, refs, extension=False):
    ivd = code in IVD
    REGISTRY[code] = dict(
        test_id=code,
        source="simulated",
        real_home_enabled=False,
        result_action="无效重核，阳性转介，阴性保留不确定性"
        if ivd
        else "先核对来源、质量和年龄，再重新规划",
        name=name,
        english=en,
        category="扩展评审" if extension else "抗原" if ivd else "生命体征",
        hardware=device,
        sample=sample,
        age="待核实" if extension else KIT["age"] if ivd else "0 至未满 13 岁合成仪器",
        indication=indication,
        exclude="急症、缺可靠依据、设备或试剂不适龄、缺质控"
        + ("、无呼吸道症状" if ivd else ""),
        format=UNITS.get(
            code, "阳性 / 阴性 / 无效 / 未测" if ivd else "未核实，不接收结果"
        ),
        quality="试剂、样本、时间、适龄、说明书及质控一致"
        if ivd
        else "设备适龄、信号有效、单位时间一致",
        references=refs,
        ifu=KIT["ifu"] if ivd else "无已验证说明书",
        home=False,
        available=not extension,
        simulation_only=True,
        limit="仅供评审，不开放家庭操作"
        if extension
        else "美国四联试剂的单项模拟通道，阴性不排除感染"
        if ivd
        else "无传感器精度保证，不独立判断病情",
        repeat="禁用" if extension else "质量不明或无效最多重测一次，紧急时不重测",
        review="未专业审核",
    )

    spec = REGISTRY[code]
    spec.update(
        device_type=device,
        sample_type=sample,
        minimum_age_months=None if extension else 6 if ivd else 0,
        maximum_age_months_exclusive=None if extension else 156,
        indications=indication,
        contraindications=spec["exclude"],
        measurement_method="只接收模拟或转录结果，禁止家庭操作指导",
        quality_requirements=spec["quality"],
        result_validity="限当前事件有效质控结果，不作为跨事件有效期承诺",
        repeat_conditions=spec["repeat"],
        evidence_ids=refs,
        regulatory_status="未核实中国家庭适用性",
        home_use_status="禁用",
    )


for code, name, en, device, why, refs in [
    (
        "temperature",
        "体温",
        "Temperature",
        "体温计",
        "核实发热或伴随全身症状",
        ["NG143", "CN"],
    ),
    (
        "respiratory_rate",
        "呼吸频率",
        "Respiratory rate",
        "呼吸计数器",
        "安静状态下核对呼吸变化",
        ["AIR", "RATE", "VITAL"],
    ),
    (
        "spo2",
        "血氧饱和度",
        "Oxygen saturation",
        "血氧探头",
        "呼吸异常线索需要核对氧合",
        ["AIR", "LUNG", "SEPSIS"],
    ),
    (
        "heart_rate",
        "心率",
        "Heart rate",
        "心率传感器",
        "发热伴其他症状时补充循环信息",
        ["HR", "VITAL", "NG143", "SCHOOL"],
    ),
    (
        "systolic",
        "收缩压",
        "Systolic pressure",
        "儿童袖带",
        "异常心率后由专业人员评估",
        ["BP", "SBP"],
    ),
    (
        "diastolic",
        "舒张压",
        "Diastolic pressure",
        "儿童袖带",
        "与收缩压配对记录",
        ["BP", "SBP"],
    ),
]:
    register(code, name, en, device, "无创模拟", why, refs)
for code, en, ref in zip(
    IVD,
    ["SARS-CoV-2", "Influenza A", "Influenza B", "RSV"],
    ["IVDLIMIT", "FLU", "FLU", "RSV"],
):
    register(
        code,
        code + "抗原",
        en + " antigen",
        KIT["kit"],
        KIT["sample"],
        "有呼吸道症状及对应接触线索，仅模拟",
        ["KIT", ref],
    )
for code, name, en, sample, ref in [
    ("multi", "呼吸道多联", "Respiratory panel", "呼吸道", "KIT"),
    ("gas", "A组链球菌", "Group A strep", "咽部", "GAS"),
    ("urine", "尿多项", "Urinalysis", "尿液", "UTI"),
    ("leu", "尿白细胞及亚硝酸盐", "Leukocyte and nitrite", "尿液", "URINE"),
    ("protein", "尿蛋白、糖及酮体", "Protein, glucose and ketones", "尿液", "DM"),
    ("rota", "轮状病毒", "Rotavirus", "粪便", "GI"),
    ("adeno", "腺病毒", "Adenovirus", "粪便", "GI"),
    ("crp", "C反应蛋白", "CRP", "血液", "NG143"),
    ("glucose", "血糖及血酮", "Glucose / ketones", "血液", "DM"),
    ("fobt", "便潜血", "Fecal occult blood", "粪便", "GI"),
]:
    register(
        code,
        name,
        en,
        "无已验证产品",
        sample,
        "仅作医院检验主题索引，尚未建立产品适应证",
        [ref],
        True,
    )


@tool
def get_available_tests(s) -> list[str]:
    return [
        k for k, v in REGISTRY.items() if v["available"] and k not in s["unavailable"]
    ]


@tool
def get_test_indications(s, test_id: str) -> dict:
    return REGISTRY[test_id]


def early(duration):
    return bool(
        re.fullmatch(
            r"今天|刚刚|刚才|昨晚|昨天|前天|[一二两三四1-4][天日]|2\s*至\s*4\s*天|(?:[1-9]|[1-8][0-9])个?小时",
            duration,
        )
    )


@tool
def check_test_eligibility(s, test_id: str) -> str:
    k = test_id
    if s["risk"] or s["single"]:
        return "已停止规划"
    if k not in s["available"]:
        return "设备或试剂不可用"
    if k in s["skipped"]:
        return "已跳过"
    if k in s.get("reported", {}):
        return "已有家长报告读数，未核实，不自动重测"
    if k in s["valid"]:
        return "已收到有效结果"
    codes = {x["id"] for x in s["refs"]}
    if not codes.intersection(REGISTRY[k]["references"]):
        return "缺少适龄依据"
    a = s["answers"]
    topics = s["topics"]
    symptoms = s["确认"]
    if k in IVD:
        if s["months"] < 6 or "KIT" not in codes:
            return "年龄或说明书依据不足"
        if "呼吸" not in topics:
            return "缺少呼吸道症状"
        if s.get("prior_ivd") or any(x in IVD for x in s["valid"]):
            return "已有抗原线索，不重复安排"
        if not early(a.get("duration", "")):
            return "病程不明确或超出早期研究范围"
        if not s["exposure"] or k != s["exposure"]:
            return "没有对应接触线索"
        if not set(REGISTRY[k]["references"]) <= codes:
            return "缺试剂或病原依据"
        return ""
    fever = "发热" in topics
    rapid = "呼吸增快" in symptoms
    if k == "temperature" and (fever or s["facts"].get("发热") == "未知"):
        return ""
    if k in ("respiratory_rate", "spo2") and "呼吸" in topics:
        if (
            rapid
            or "喘息" in symptoms
            or s["history"]
            or fever
            or ("咳嗽" in symptoms and s.get("policy") != "3.1")
        ):
            return ""
    if (
        k == "heart_rate"
        and fever
        and ("temperature" in s["valid"] or "temperature" in s.get("reported", {}))
    ):
        if s["months"] < 60 or "SCHOOL" in codes and len(topics) > 1:
            return ""
    if k == "respiratory_rate" and fever and s["months"] < 60 and "NG143" in codes:
        return ""
    if k in ("systolic", "diastolic"):
        return "仅在专业环境下成对模拟；心率异常直接转介，不等待血压"
    return "暂无相应指征"


@tool
def request_device_measurement(s, test_id: str) -> dict:
    return {
        "source": "simulated",
        "device_id": "sim-01",
        "test_id": test_id,
        "unit": UNITS[test_id],
    }


@tool
def request_ivd_test(s, test_id: str) -> dict:
    return {
        "source": "simulated",
        "device_id": "sim-ivd",
        "test_id": test_id,
        "unit": "定性",
        "metadata": KIT,
    }


def build(s):
    s["valid"] = {
        x["type"]: x["value"] for x in s["measurements"] if x["quality"] == "valid"
    }
    s["available"] = get_available_tests(s)
    s["excluded"] = {}
    s["tasks"] = []
    s["optional"] = []
    s["plan"] = []
    for k in [
        "temperature",
        "respiratory_rate",
        "spo2",
        "heart_rate",
        "systolic",
        "diastolic",
        *IVD,
    ]:
        reason = check_test_eligibility(s, test_id=k)
        if reason:
            s["excluded"][k] = reason
            continue
        meta = get_test_indications(s, test_id=k)
        codes = [x["id"] for x in s["refs"] if x["id"] in meta["references"]]
        # Eligible, not prescribed. An optional action needs a grounded model vote.
        optional = (
            k == "heart_rate" and len(s["topics"]) == 1 and s["severity"] != "重"
        ) or (k == "respiratory_rate" and "呼吸" not in s["topics"])
        if optional and (
            s.get("optional_used")
            or not (
                "temperature" in s["valid"] or "temperature" in s.get("reported", {})
            )
        ):
            s["excluded"][k] = "暂不追加发热相关模拟指标"
            continue
        if optional:
            codes = (
                ["NG143"]
                if k == "respiratory_rate"
                else [c for c in codes if c in ("HR", "NG143")]
            )
        (s["optional"] if optional else s["tasks"]).append(
            dict(
                test_id=k,
                name=meta["name"],
                why="、".join(s["确认"])
                + " · "
                + (
                    "补充发热评估中的" + meta["name"] + "（专业评估模拟）"
                    if optional
                    else meta["indication"]
                ),
                priority=3 if k in IVD else 2 if k == "heart_rate" else 1,
                missing=s["candidates"],
                references=codes,
                applicability=meta["age"] + " · " + meta["limit"],
                hardware=meta["hardware"],
                status="待检测",
                skippable=True,
                next="阳性转介，阴性不能排除感染，无效不采信"
                if k in IVD
                else "收到后复核质量及适龄风险，再决定是否继续",
            )
        )
    if "呼吸增快" in s["确认"]:
        s["tasks"].sort(key=lambda x: x["test_id"] != "respiratory_rate")
    s["plan"] = [x["test_id"] for x in s["tasks"]]
    s["choices"] = [] if "danger" in s["candidates"] else s["tasks"] + s["optional"]


@tool
def plan_next_action(s) -> str:
    if s["risk"]:
        return "report"
    if s.get("retry"):
        return "measure"
    pending = s["candidates"]
    if (
        s.get("policy") == "3.1"
        and pending
        and s["question_cards"][pending[0]]["safety_priority"] < 2
    ):
        return pending[0]
    if (
        s.get("policy") == "3.1"
        and s["plan"]
        and ("呼吸增快" in s["确认"] or s["plan"][0] in IVD)
    ):
        return "measure"
    if "danger" in pending:
        return "danger"
    if (
        "temperature" in s["plan"]
        and "发热" in s["topics"]
        and len(s["topics"]) > 1
        and not s["measurements"]
    ):
        return "measure"
    if pending:
        return pending[0]
    return "measure" if s["plan"] else "report"


def dispatch(s):
    s["request"] = None
    if s["step"] == "measure" and s["plan"]:
        k = s["plan"][0]
        s["request"] = (request_ivd_test if k in IVD else request_device_measurement)(
            s, test_id=k
        )
