"""Only bibliographic metadata and original topic labels are indexed."""

import json
import os
import sqlite3
import time

import httpx

SOURCES = [
    (
        "CN",
        "国家卫健委 · 孩子出现这些症状要及时就诊！",
        "2020-02",
        "就诊信号",
        "中国大陆",
        0,
        156,
        "https://www.nhc.gov.cn/xcs/kpzs/202002/a4be2cea034b4e1c8e2a1b8b337ad6d8.shtml",
        "危险 发热 呼吸 消化",
    ),
    (
        "AIR",
        "国家卫健委 · 2026 年 1 月 13 日新闻发布会",
        "2026-01-13",
        "儿童肺炎体征答问",
        "中国大陆",
        0,
        156,
        "https://www.nhc.gov.cn/xcs/c100122/202601/b805b5cc607941f1a4445a8b297bf4e9.shtml",
        "呼吸 危险",
    ),
    (
        "GI",
        "儿童急性感染性腹泻病诊疗规范",
        "2020",
        "临床表现与脱水",
        "中国大陆",
        0,
        156,
        "https://www.nhc.gov.cn/cms-search/downFiles/67400070881e472c91e8abb995795b5d.pdf",
        "消化",
    ),
    (
        "IMCI",
        "WHO · IMCI Chart Booklet",
        "2014",
        "General danger signs · p.1",
        "全球",
        2,
        60,
        "https://cdn.who.int/media/docs/default-source/mca-documents/child/imci-integrated-management-of-childhood-illness/imci-in-service-training/imci-chart-booklet.pdf",
        "危险 消化 呼吸",
    ),
    (
        "NG143",
        "NICE · Fever in under 5s",
        "2019 / 2021",
        "1.2、表 2、1.3、1.7",
        "英国",
        0,
        60,
        "https://www.nice.org.uk/guidance/ng143/chapter/Recommendations",
        "发热 危险",
    ),
    (
        "NG9",
        "NICE · Bronchiolitis in children",
        "2015 / 2021",
        "1.2.1 转诊",
        "英国",
        0,
        24,
        "https://www.nice.org.uk/guidance/ng9/chapter/Recommendations",
        "呼吸",
    ),
    (
        "CG84",
        "NICE · Diarrhoea and vomiting",
        "2009",
        "1.2.1 脱水评估",
        "英国",
        0,
        60,
        "https://www.nice.org.uk/guidance/cg84/chapter/Recommendations",
        "消化",
    ),
]


def catalog():
    return [
        dict(
            zip(
                "id title version section region min_month max_exclusive url tags".split(),
                row,
            ),
            review="未专业审核",
            license="仅书目和自拟标签，未授权转载正文",
        )
        for row in SOURCES
    ]


def search(tags, months):
    if os.getenv("EVIDENCE_OFF") == "1":
        return []
    try:
        db = sqlite3.connect(":memory:")
        with db:
            db.execute("create virtual table idx using fts5(code,tags)")
            docs = catalog()
            db.executemany(
                "insert into idx values(?,?)",
                [
                    (d["id"], d["tags"])
                    for d in docs
                    if d["min_month"] <= months < d["max_exclusive"]
                ],
            )
            ids = [
                r[0]
                for r in db.execute(
                    "select code from idx where idx match ? order by rank",
                    (" OR ".join(tags or ["危险"]),),
                )
            ]
            return [next(d for d in docs if d["id"] == i) for i in ids]
    except sqlite3.Error:
        return []
    finally:
        if "db" in locals():
            db.close()


LABELS = ["呼吸", "发热", "消化", "其他"]


def classify(message, refs):
    # Never send a free-form case, identifier, file or history off the loopback interface.
    base = os.getenv("MODEL_URL", "http://127.0.0.1:18085/v1")
    model = os.getenv("MODEL_NAME", "qwen3")
    local = httpx.URL(base).host in {"127.0.0.1", "localhost", "::1"}
    if not refs or not local:
        return {"status": "未启用本地推理"}
    return request_label(base, model, message, [d["id"] for d in refs])


def request_label(base, model, message, codes, key=None):
    schema = {
        "type": "object",
        "properties": {"topic": {"type": "string", "enum": LABELS}},
        "required": ["topic"],
        "additionalProperties": False,
    }
    prompt = (
        "你负责中文症状分类，只输出 JSON。示例：今天一直咳嗽→呼吸；发烧了→发热；拉肚子、腹泻、呕吐、肚子疼→消化；不清楚→其他。参考索引："
        + ",".join(codes)
    )
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": prompt},
            {"role": "user", "content": message + " /no_think"},
        ],
        "temperature": 0,
        "max_tokens": 64,
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "topic", "strict": True, "schema": schema},
        },
    }
    start = time.perf_counter()
    try:
        with httpx.Client(timeout=18, trust_env=False) as c:
            res = (
                c.post(
                    base.rstrip("/") + "/chat/completions",
                    json=payload,
                    headers={"Authorization": "Bearer " + key} if key else {},
                )
                .raise_for_status()
                .json()
            )
        data = json.loads(res["choices"][0]["message"]["content"])
        if data != {"topic": data["topic"]} or data["topic"] not in LABELS:
            raise ValueError()
        usage = res.get("usage") or {}
        return {
            "status": "成功",
            "model": model,
            "topic": data["topic"],
            "ms": round((time.perf_counter() - start) * 1000),
            "tokens": {
                k: usage.get(k)
                for k in ("prompt_tokens", "completion_tokens", "total_tokens")
            },
            "cost_cny": 0 if not key else None,
        }
    except (ValueError, KeyError, IndexError, TypeError, httpx.HTTPError):
        return {
            "status": "模型不可用或输出无效，使用规则",
            "ms": round((time.perf_counter() - start) * 1000),
        }
