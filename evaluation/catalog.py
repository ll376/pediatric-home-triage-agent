"""Source catalogue. Hash the distributed excerpts and notes, never imply a full document copy."""

import json, hashlib, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.evidence import ROWS, active
from backend.prompts import PARTS, VERSION
from backend.planner import REGISTRY

P = Path("reports")
P.mkdir(exist_ok=True)
docs = {}
chunks = []
for x in ROWS:
    source = x["doc"]
    d = docs.setdefault(
        source,
        dict(
            document_id=source,
            title=x["title"],
            source_url=x["url"],
            organization=x["publisher"],
            country=x["region"],
            publication_date=x["published"],
            updated_date="源站变更未持续监控",
            version=x["version"],
            license=x["license"],
            document_type="原站资料索引 · 仅存本地摘录或自撰摘要",
            age_range=[],
            disease_category=[],
            evidence_level=x["level"],
            review_status=x["review"],
            retrieved_at="原始下载时间未完整留存",
            chunks=[],
        ),
    )
    d["chunks"].append(x["id"])
    d["age_range"].append([x["min_month"], x["max_exclusive"]])
    d["disease_category"].append(x["scene"])
    chunks.append(
        dict(
            chunk_id=x["id"],
            document_id=source,
            content=x["body"],
            section=x["section"],
            page=4 if x["id"] == "KIT" else None,
            age_range=d["age_range"][-1],
            topic=x["tags"],
            source_reference=x["url"],
            effective_status="可供研究" if active(x) else "停用",
            applicability=x["limit"],
            collections=x["collections"],
            kind=x["kind"],
            exclusion_conditions="不符合年龄、适用场景、有效性或证据冲突时排除",
            review=x["review"],
            local_update=x["updated"],
        )
    )
for d in docs.values():
    d["content_hash"] = hashlib.sha256(
        "\n".join(
            x["content"] for x in chunks if x["document_id"] == d["document_id"]
        ).encode()
    ).hexdigest()


def write(name, obj):
    (P / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", "utf8")


write("sources.json", dict(documents=docs, chunks=chunks))
write("tools.json", REGISTRY)
samples = []
for name in ["v3-model", "v31-model", "v31-model-dynamic-sample"]:
    src = Path(".tools/replays/" + name + ".jsonl")
    if not src.exists():
        continue
    for line in src.read_text("utf8").splitlines():
        row = json.loads(line)
        if row["case"] not in [1, 3, 4, 5, 7, 9, 13, 20]:
            continue
        x = row["events"][0]
        samples.append(
            dict(
                run=name,
                case=row["case"],
                months=row["months"],
                input=x["input"],
                facts=x["facts"],
                available=x["candidates"],
                menu=x["model"].get("menu"),
                evidence=x["refs"],
                output=x["model"].get("proposal"),
                suggested=x["model"].get("action"),
                accepted=x["model"].get("accepted"),
                executed=x["step"],
                review=x["review"],
            )
        )
write(
    "prompt_samples.json",
    dict(version=VERSION, modules=PARTS, sanitized_samples=samples),
)
