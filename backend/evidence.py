"""Curated summaries and attributed CDC excerpts."""

import hashlib
import sqlite3
import json
import os
import re
import math
from collections import Counter
from pathlib import Path
from .sources import SOURCES
from . import semantic

DOC = {k: (n, v, region, url) for k, n, v, _, region, _, _, url, _ in SOURCES}
DOC.update(
    {
        "AAP": (
            "AAP · Fever: When to Call the Pediatrician",
            "网页核对 2026-12-16",
            "美国",
            "https://www.healthychildren.org/English/health-issues/conditions/fever/Pages/When-to-Call-the-Pediatrician.aspx",
        ),
        "DM": (
            "NICE NG18 · Diabetes in children and young people",
            "2015 / 2023",
            "英国",
            "https://www.nice.org.uk/guidance/ng18/chapter/recommendations",
        ),
        "YI": (
            "WHO · Serious bacterial infections in infants 0–59 days",
            "2024",
            "全球",
            "https://www.who.int/publications/i/item/9789240102903/",
        ),
        "UTI": (
            "NICE NG224 · Urinary tract infection in under 16s",
            "2022",
            "英国",
            "https://www.nice.org.uk/guidance/ng224/chapter/Recommendations",
        ),
        "SEP": (
            "NICE NG254 · Suspected sepsis in under 16s",
            "2025",
            "英国",
            "https://www.nice.org.uk/guidance/ng254/chapter/Evaluating-risk-level",
        ),
        "PED": (
            "Fleming 等 · 儿童心率和呼吸频率系统综述",
            "2011",
            "多地区",
            "https://pmc.ncbi.nlm.nih.gov/articles/PMC3789232/",
        ),
        "KIT": (
            "FDA K251749 · Flowflex Plus RSV + Flu A/B + COVID Home Test",
            "K251749 / 2025",
            "美国",
            "https://www.accessdata.fda.gov/cdrh_docs/pdf25/K251749.pdf",
        ),
        "FLU": (
            "CDC · Rapid Influenza Diagnostic Tests",
            "网页核对 2026-12-16",
            "美国",
            "https://www.cdc.gov/flu/hcp/testing-methods/clinician_guidance_ridt.html",
        ),
        "RSV": (
            "CDC · Diagnostic Testing for RSV",
            "网页核对 2026-12-16",
            "美国",
            "https://www.cdc.gov/rsv/hcp/clinical-overview/diagnostic-testing.html",
        ),
        "GAS": (
            "CDC · Group A Streptococcal Pharyngitis",
            "网页核对 2026-12-16",
            "美国",
            "https://www.cdc.gov/group-a-strep/hcp/clinical-guidance/strep-throat.html",
        ),
        "NMPA": (
            "国家药监局网站 · 抗原自测常见问题",
            "2022-03-15",
            "中国大陆",
            "https://english.nmpa.gov.cn/2022-03/15/c_725712.htm",
        ),
    }
)


DOC["RETURN"] = (
    "CDC · About Respiratory Illnesses",
    "网页核对 2026-12-18",
    "美国",
    "https://www.cdc.gov/respiratory-viruses/about/",
)


for code, title, slug in [
    ("COUGH", "Cough", "cough"),
    ("PAIN", "Abdominal pain - acute", "Abdominal_pain_-_acute"),
    ("FLUID", "Dehydration", "Dehydration"),
]:
    DOC[code] = (
        "RCH Melbourne · " + title,
        "网页核对 2026-12-20",
        "澳大利亚",
        "https://www.rch.org.au/clinicalguide/guideline_index/" + slug + "/",
    )

COLLECTIONS = dict(
    A="IMCI CN",
    B="NEO BABY VITAL",
    C="AIR RAPID COUGH LUNG",
    D="NG143 AAP F5",
    E="GI CG84 PAIN",
    F="FLUID CG84",
    G="CN IMCI SEPSIS",
    H="HR RATE VITAL BP",
    I="KIT BP NG143",
    J="KIT FLU_TEXT RSV_TEXT",
    K="CN AAP",
    L="CHECK",
    M="RELAPSE RETURN_TEXT CARE",
    N="AAP COUGH",
    O="CARE FLUID",
)


def active(r):
    from datetime import date

    return r.get("effective_status", "active") == "active" and (
        not r.get("expires") or r["expires"] >= date.today().isoformat()
    )


def sections(text, limit=160):
    """Parse reviewed sections only. Split at sentence boundaries, retaining section metadata."""
    for line in text.splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        code, *metadata, body = [x.strip() for x in line.split("|")]
        if len(metadata) != 6 or not body:
            raise ValueError(code)
        pieces, part = [], ""
        for sentence in re.split(r"(?<=[。！？])|(?<=\. )", body):
            if not sentence:
                continue
            if len(sentence) > limit:
                raise ValueError(f"Review long sentence in {code}")
            if part and len(part + sentence) > limit:
                pieces.append(part)
                part = ""
            part += sentence
        pieces.append(part)
        for index, value in enumerate(pieces):
            key = code if not index else f"{code}_{index + 1}"
            yield key, *metadata, value, code.endswith("_TEXT")


def catalog():
    rows = []
    text = Path(__file__).with_name("abstracts.txt").read_text("utf8")
    for code, doc, sec, a, b, scene, tags, body, excerpt in sections(text):
        title, v, region, url = DOC[doc]
        if not (
            body and sec and url.startswith("https://") and 0 <= int(a) < int(b) <= 156
        ) or any(d["id"] == code for d in rows):
            raise ValueError(code)
        rows.append(
            dict(
                id=code,
                collections=[k for k, vv in COLLECTIONS.items() if code in vv.split()]
                or ["A"],
                effective_status="active",
                expires=None,
                page=None,
                level="未分级",
                doc=doc,
                title=title,
                version=v,
                region=region,
                url=url,
                section=sec,
                min_month=int(a),
                max_exclusive=int(b),
                scene=scene,
                tags=tags,
                body=body,
                kind="原文短引" if excerpt else "自撰事实摘要",
                license="Source: CDC · 仅引一条事实。引用不表示 CDC、ATSDR、HHS 或美国政府认可本产品。"
                if excerpt
                else "自撰事实摘要，禁止据此转载原文",
                review="未专业审核",
                limit="仅0至59天，须核对精确日龄"
                if code == "NEO"
                else "仅限所列场景与月龄的合成研究",
                publisher=title.split(" · ")[0]
                if " · " in title
                else ("国家卫健委" if doc == "GI" else title),
                published=v if "核对" not in v else "原发布日期未核实",
                updated="2026-12-20"
                if code in ("PAIN", "FLUID", "COUGH")
                else "2026-12-18"
                if code in ("RETURN_TEXT", "FLU_TEXT", "CHECK", "RELAPSE", "RAPID")
                else "2026-12-16",
                digest=hashlib.sha256(body.encode("utf8")).hexdigest()[:16],
            )
        )
    return rows


ROWS = catalog()
BY_ID = {r["id"]: r for r in ROWS}


def vector(text):
    v = Counter()
    for w in re.findall("[一-龥a-z0-9]+", text.lower()):
        for n in (1, 2, 3):
            for i in range(len(w) - n + 1):
                v[w[i : i + n]] += n
    norm = math.sqrt(sum(x * x for x in v.values())) or 1
    return {k: x / norm for k, x in v.items()}


Path(".runtime").mkdir(exist_ok=True)
INDEX = Path(".runtime") / (
    "kb-" + hashlib.sha256(json.dumps(ROWS).encode()).hexdigest()[:12] + ".db"
)


def build():
    with sqlite3.connect(INDEX) as c:
        c.execute(
            "create virtual table if not exists chunks using fts5(code UNINDEXED,terms,vec UNINDEXED)"
        )
        if c.execute("select count(*) from chunks").fetchone()[0] != len(ROWS):
            c.execute("delete from chunks")
            for r in ROWS:
                v = vector(r["tags"] + " " + r["body"])
                c.execute(
                    "insert into chunks values(?,?,?)",
                    (r["id"], " ".join(v), json.dumps(v)),
                )


build()


def search(tags, months, *, region=None, days=None):
    if os.getenv("EVIDENCE_OFF") == "1":
        return []
    q = vector(" ".join(tags or ["危险"])[:200])
    if not q:
        return []
    try:
        with sqlite3.connect(INDEX) as c:
            kw = {
                k: 1 / (i + 1)
                for i, (k,) in enumerate(
                    c.execute(
                        "select code from chunks where chunks match ? order by rank",
                        (" OR ".join('"' + x + '"' for x in list(q)[:100]),),
                    )
                )
            }
            semantic_scores = semantic.rank(ROWS, " ".join(tags)[:200])
            scored = []
            for k, v in c.execute("select code,vec from chunks"):
                r = BY_ID[k]
                if not active(r) or not r["min_month"] <= months < r["max_exclusive"]:
                    continue
                if region and r["region"] not in (region, "全球"):
                    continue
                if k == "NEO" and (
                    days is not None and days >= 60 or days is None and months >= 2
                ):
                    continue
                vec = json.loads(v)
                score = sum(x * vec.get(w, 0) for w, x in q.items()) + 0.15 * kw.get(
                    k, 0
                )
                exact = set(tags) & set(r["tags"].split())
                dense = semantic_scores.get(k, 0)
                if exact or score > 0.075 or dense > 0.62:
                    scored.append(
                        dict(
                            r,
                            semantic=dense,
                            lexical=round(score, 5),
                            score=round(
                                score
                                + len(exact)
                                + 0.85 * dense
                                + (0.03 if r["region"] == "中国大陆" else 0),
                                4,
                            ),
                        )
                    )
            return sorted(scored, key=lambda r: -r["score"])[:16]
    except (sqlite3.Error, ValueError, KeyError):
        return []
