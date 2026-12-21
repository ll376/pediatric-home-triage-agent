"""固定相关性标注，空位按未命中计算。"""

from .library import ROOT, DB, load, search, semantic
import sqlite3
from contextlib import closing
import json


def run(fn):
    rows = []
    for t in load(ROOT / "07_检索评测/金标.json"):
        hits = fn(t["query"], months=t["months"])["hits"][:5]
        got = [x["chunk_id"] for x in hits]
        gold = t["expected"]
        good = len(set(gold) & set(got))
        rows.append(
            dict(
                query=t["query"],
                got=got,
                miss=sorted(set(gold) - set(got)),
                wrong=sorted(set(got) & set(t["forbidden"])),
                precision=good / 5,
                recall=good / len(gold) if gold else None,
                age_errors=sum(
                    not x["age_range"][0] <= t["months"] < x["age_range"][1]
                    for x in hits
                ),
            )
        )
    pos = [r for r in rows if r["recall"] is not None]
    return dict(
        n=len(rows),
        positive=len(pos),
        precision=sum(r["precision"] for r in pos) / len(pos),
        recall=sum(r["recall"] for r in pos) / len(pos),
        false_hits=sum(bool(r["got"]) for r in rows if r["recall"] is None),
        wrong=sum(len(r["wrong"]) for r in rows),
        age_errors=sum(r["age_errors"] for r in rows),
        rows=rows,
    )


if __name__ == "__main__":
    with closing(sqlite3.connect(DB.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        if (
            semantic.encoder() is None
            or db.execute("select version from config").fetchone()[0]
            != semantic.VERSION
            or db.execute("select count(*), count(embedding) from chunks").fetchone()
            != (39, 39)
        ):
            raise SystemExit("基准要求原始39条片段和完整的本地BGE向量")
    result = run(search)
    print({k: v for k, v in result.items() if k != "rows"})
    (ROOT / "08_报告" / "优化后.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=1), "utf8"
    )
