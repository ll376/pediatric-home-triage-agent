import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend import evidence as kb
from backend import semantic

cases = []
for line in Path("evaluation/rag_cases.txt").read_text("utf8").splitlines():
    m, q, ids = line.split("|")
    gold = set(ids.split())
    hits = kb.search([q], int(m))[:5]
    got = [x["id"] for x in hits]
    assert all(k in kb.BY_ID for k in gold)
    cases.append(
        dict(
            query=q,
            age=int(m),
            gold=sorted(gold),
            top=got,
            recall=len(gold.intersection(got)) / len(gold),
            precision=len(gold.intersection(got)) / 5,
            rr=next((1 / (i + 1) for i, k in enumerate(got) if k in gold), 0),
            age_errors=sum(
                not r["min_month"] <= int(m) < r["max_exclusive"] for r in hits
            ),
            expired=sum(not kb.active(r) for r in hits),
            foreign=sum(r["region"] not in ("中国", "中国大陆", "全球") for r in hits),
        )
    )


def mean(k):
    return round(sum(r[k] for r in cases) / len(cases), 4)


stats = {k: mean(k) for k in ("recall", "precision", "rr")}
stats.update(
    size=len(cases),
    coverage=sum(bool(r["rr"]) for r in cases),
    age_errors=sum(x["age_errors"] for x in cases),
    expired=sum(x["expired"] for x in cases),
    hits=sum(len(x["top"]) for x in cases),
    foreign=sum(x["foreign"] for x in cases),
    docs=len(set(r["doc"] for r in kb.ROWS)),
    chunks=len(kb.ROWS),
    bge=semantic.encoder() is not None,
)
Path("reports").mkdir(exist_ok=True)
Path("reports/rag.json").write_text(
    json.dumps(dict(stats=stats, cases=cases), ensure_ascii=False, indent=2), "utf8"
)
print(stats)
for r in cases:
    if r["recall"] < 1:
        print(r["query"], r["gold"], r["top"])
