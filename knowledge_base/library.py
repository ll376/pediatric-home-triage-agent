"""Offline literature workbench. Never writes to the encounter or agent indexes."""

import json
import sqlite3
import re
import hashlib
import zipfile
import csv
from contextlib import closing
from pathlib import Path
from html.parser import HTMLParser
from xml.etree import ElementTree as ET
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from backend import semantic
from pydantic import BaseModel, Field, HttpUrl, StrictBool

ROOT = Path(__file__).resolve().parent


def load(p):
    return json.loads(p.read_text("utf8"))


DOM = load(ROOT / "01_分类目录/知识域.json")
DB = ROOT / "06_检索索引/library.db"


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Metadata(BaseModel):
    document_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    title: str
    organization: str
    source_url: HttpUrl
    country: str
    publication_date: str | None
    updated_date: str | None
    version: str
    license: str
    age_range: tuple[int, int]
    disease_category: tuple[str, str]
    document_type: str
    evidence_level: str
    rights_confirmed: StrictBool


class HTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.lines = []
        self.buf = []
        self.ignore = 0
        self.heading = False

    def flush(self):
        text = " ".join("".join(self.buf).split())
        if text:
            self.lines.append((self.heading, text))
        self.buf = []

    def handle_starttag(self, t, a):
        if t in ("style", "script", "noscript", "head"):
            self.ignore += 1
        if t in ("div", "p", "br", "li", "tr", "td", "section") or re.fullmatch(
            "h[1-6]", t
        ):
            self.flush()
            self.heading = t.startswith("h")

    def handle_endtag(self, t):
        if t in ("style", "script", "noscript", "head"):
            self.ignore = max(0, self.ignore - 1)
        if t in ("div", "p", "li", "tr", "td", "section") or re.fullmatch("h[1-6]", t):
            self.flush()
            self.heading = False

    def handle_data(self, s):
        if not self.ignore:
            self.buf.append(s)


def lines(p):
    ext = p.suffix.lower()
    if ext == ".pdf":
        from pypdf import PdfReader

        pdf = PdfReader(p)
        if pdf.is_encrypted or len(pdf.pages) > 300:
            raise ValueError("加密或过长 PDF")
        for page, obj in enumerate(pdf.pages, 1):
            for n, t in enumerate(obj.extract_text().splitlines(), 1):
                yield (
                    page,
                    n,
                    bool(
                        re.match(
                            r"^(第.{1,8}[章节]|[一二三四五六七八九十]+、|\d+(\.\d+)*\s)",
                            t,
                        )
                        and len(t) < 48
                    ),
                    t,
                )
    elif ext == ".docx":
        with zipfile.ZipFile(p) as f:
            if sum(x.file_size for x in f.infolist()) > 32000000:
                raise ValueError("解压体积过大")
            raw = f.read("word/document.xml")
            if b"<!DOCTYPE" in raw.upper():
                raise ValueError("禁用 DTD")
            for n, para in enumerate(ET.fromstring(raw).findall(".//{*}p"), 1):
                style = para.find("./{*}pPr/{*}pStyle")
                yield (
                    None,
                    n,
                    style is not None
                    and bool(re.search("heading|标题", str(style.attrib), re.I)),
                    "".join(x.text or "" for x in para.findall(".//{*}t")),
                )
    elif ext in (".md", ".markdown"):
        for n, t in enumerate(p.read_text("utf-8-sig").splitlines(), 1):
            yield None, n, bool(re.match(r"^#{1,6}\s", t)), t.lstrip("# ")
    elif ext in (".html", ".htm"):
        h = HTML()
        h.feed(p.read_text("utf-8-sig"))
        h.close()
        h.flush()
        for n, (heading, t) in enumerate(h.lines, 1):
            yield None, n, heading, t
    else:
        raise ValueError("格式不支持")


def parse(p, domain):
    meta = Metadata.model_validate(load(p.with_suffix(".json"))).model_dump(mode="json")
    a, b = meta["age_range"]
    l2, l3 = meta["disease_category"]
    if (
        not meta["rights_confirmed"]
        or not 0 <= a < b <= 156
        or l3 not in DOM[domain]["classes"].get(l2, [])
        or p.stat().st_size > 16000000
        or not meta["license"].strip()
    ):
        raise ValueError("请核对许可、月龄、分类和大小")
    meta.update(content_hash=sha(p.read_bytes()), review_status="RAW", domain=domain)
    section = "正文"
    chunks = {}
    for page, n, heading, text in lines(p):
        text = " ".join(text.split())
        if not text:
            continue
        if heading:
            section = text
        for start in range(0, len(text), 180):
            piece = text[start : start + 180]
            code = meta["document_id"] + "-" + sha(piece.encode())[:20]
            loc = dict(section=section, page_number=page, block=n, offset=start)
            row = chunks.setdefault(
                code,
                dict(
                    chunk_id=code,
                    document_id=meta["document_id"],
                    content=piece,
                    **loc,
                    locations=[],
                    age_range=[a, b],
                    topic=l3,
                    source_reference=meta["source_url"],
                    evidence_level=meta["evidence_level"],
                    review_status="EXTRACTED",
                    effective_status="UNVERIFIED",
                    domain=domain,
                ),
            )
            row["locations"].append(loc)
    if not chunks:
        raise ValueError("无可提取文字，扫描件须另行核对")
    meta["review_status"] = "EXTRACTED"
    return meta, list(chunks.values())


def tokens(text):
    return " ".join(
        dict.fromkeys(
            w[i : i + n]
            for w in re.findall("[一-龥a-z0-9]+", text.lower())
            for n in (1, 2, 3)
            for i in range(len(w) - n + 1)
        )
    )


def collect():
    old = load(ROOT.parent / "reports/sources.json")
    docs = old["documents"]
    parts = old["chunks"]
    for d in docs.values():
        d.update(review_status="PENDING_REVIEW", domain=[])
    for x in parts:
        (k,) = [k for k, d in DOM.items() if x["chunk_id"] in d["legacy"]]
        x.update(
            domain=k,
            page_number=x.get("page"),
            review_status="PENDING_REVIEW",
            effective_status="UNVERIFIED",
        )
        d = docs[x["document_id"]]
        if k not in d["domain"]:
            d["domain"].append(k)
    seen = set()
    for k, dom in DOM.items():
        folder = ROOT / "03_文献" / (k + "_" + dom["name"])
        for p in sorted(folder.glob("*")):
            if p.name == "README.md" or p.suffix.lower() not in (
                ".pdf",
                ".html",
                ".htm",
                ".docx",
                ".md",
                ".markdown",
            ):
                continue
            if (
                p.with_suffix(".json").is_symlink()
                or p.is_symlink()
                or not p.resolve().is_relative_to(folder.resolve())
            ):
                raise ValueError("不允许外部路径")
            d, xs = parse(p, k)
            if d["document_id"] in docs or d["content_hash"] in seen:
                raise ValueError("文献编号或文件内容重复，请合并来源")
            seen.add(d["content_hash"])
            d.update(domain=[k], review_status="PENDING_REVIEW")
            docs[d["document_id"]] = d
            for x in xs:
                x["review_status"] = "PENDING_REVIEW"
            parts.extend(xs)
    for d in docs.values():
        d["state_history"] = (
            ["RAW", "EXTRACTED", "PENDING_REVIEW"]
            if d.get("rights_confirmed")
            else ["PENDING_REVIEW"]
        )
        review = ROOT / "05_专业审核" / (d["document_id"] + ".json")
        if not review.exists():
            continue
        record = load(review)
        state = record["review_status"]
        if (
            state not in ("PENDING_REVIEW", "EXPIRED", "REJECTED")
            or record.get("document_id") != d["document_id"]
            or record["content_hash"] != d["content_hash"]
            or not record.get("reviewer")
            or not record.get("review_date")
            or record["version"] != d["version"]
        ):
            raise ValueError("审核记录不完整、版本变更或未验证的专业批准")
        d.update(
            review_status=state,
            reviewer=record["reviewer"],
            review_date=record["review_date"],
        )
        d["state_history"].append(state)
        for x in parts:
            if x["document_id"] == d["document_id"]:
                x.update(
                    review_status=state,
                    effective_status="EXPIRED" if state == "EXPIRED" else "UNVERIFIED",
                )
    return docs, parts


def export(docs, parts):
    folder = ROOT / "08_报告"
    folder.mkdir(exist_ok=True)
    for name, fields, rows in [
        (
            "文献登记表",
            "文献编号:document_id 标题:title 机构:organization 来源:source_url 地区:country 发布日期:publication_date 更新日期:updated_date 版本:version 许可:license 月龄范围:age_range 知识域:domain 分类:disease_category 文献类型:document_type 内容指纹:content_hash 审核状态:review_status",
            docs.values(),
        ),
        (
            "知识片段登记表",
            "片段编号:chunk_id 文献编号:document_id 知识域:domain 内容:content 章节:section 页码:page_number 文本块:block 偏移:offset 月龄范围:age_range 主题:topic 来源:source_reference 证据级别:evidence_level 审核状态:review_status 有效状态:effective_status 检索入库:rag_status 生产可用:production",
            parts,
        ),
        (
            "来源与许可",
            "文献编号:document_id 来源:source_url 机构:organization 版本:version 许可:license 审核状态:review_status",
            docs.values(),
        ),
    ]:
        titles, keys = zip(*(v.split(":") for v in fields.split()))
        with (folder / ("本地" + name + ".csv")).open(
            "w", encoding="utf-8-sig", newline=""
        ) as f:
            writer = csv.writer(f)
            writer.writerow(titles)
            for row in rows:
                values = [
                    str(row.get(k) if row.get(k) is not None else "") for k in keys
                ]
                writer.writerow(
                    [
                        "'" + v if v.lstrip().startswith(("=", "+", "-", "@")) else v
                        for v in values
                    ]
                )


def build(path=DB):
    docs, parts = collect()
    model = semantic.encoder()
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as c, c:
        c.execute("begin immediate")
        c.execute("create table if not exists documents(id text primary key,meta text)")
        c.execute(
            "create table if not exists chunks(id text primary key,doc text,domain text,lo int,hi int,meta text,embedding blob)"
        )
        c.execute(
            "create virtual table if not exists terms using fts5(id unindexed, words)"
        )
        c.execute("create table if not exists config(version text)")
        for t in ("terms", "chunks", "documents", "config"):
            c.execute("delete from " + t)
        c.execute("insert into config values(?)", (semantic.VERSION if model else "",))
        c.executemany(
            "insert into documents values(?,?)",
            [(i, json.dumps(d)) for i, d in docs.items()],
        )
        for x in parts:
            text = x["topic"] + " " + x["content"]
            vec = model.encode(text).astype("<f4").tobytes() if model else None
            x.update(
                rag_status="已停用"
                if x["review_status"] in ("REJECTED", "EXPIRED")
                else "仅测试 · FTS5" + (" + BGE" if model else ""),
                production=False,
            )
            c.execute(
                "insert into chunks values(?,?,?,?,?,?,?)",
                (
                    x["chunk_id"],
                    x["document_id"],
                    x["domain"],
                    *x["age_range"],
                    json.dumps(x),
                    vec,
                ),
            )
            if x["review_status"] in ("REJECTED", "EXPIRED"):
                c.execute(
                    "update chunks set embedding=null where id=?", (x["chunk_id"],)
                )
            else:
                c.execute(
                    "insert into terms values(?,?)", (x["chunk_id"], tokens(text))
                )
    if path == DB:
        export(docs, parts)
        (ROOT / "04_处理结果").mkdir(exist_ok=True)
        (ROOT / "04_处理结果/片段.json").write_text(
            json.dumps(parts, ensure_ascii=False, indent=2), "utf8"
        )
    return len(docs), len(parts), bool(model)


ALIASES = load(ROOT / "01_分类目录/同义词.json")


def focus(query):
    clauses = re.split(
        r"[，,。；;！？]|但是|但|只是|而是|不过",
        query.lower().replace("没测出来", "阴性"),
    )
    positive = [
        re.split(r"没有|并无|未出现|没(?!测)|否认|不(?=发热|咳嗽|发烧)", c)[0]
        for c in clauses
    ]
    q = " ".join(positive).strip()
    return " ".join([q] + [v for k, v in ALIASES.items() if k in q]).strip()


def prepare_import(hit):
    """只返回契约预检，未接入外部审签验证器，永不写 Agent。"""
    reasons = ["外部签名验证及生产发布未启用"]
    if any(x.get("review_status") != "APPROVED" for x in (hit, hit["document"])):
        reasons.append("缺少专业审核")
    if not hit["document"].get("rights_confirmed"):
        reasons.append("缺少使用授权")
    if hit["effective_status"] != "VERIFIED":
        reasons.append("有效性未确认")
    return dict(
        chunk_id=hit["chunk_id"],
        citation=hit["citation"],
        allowed=False,
        reasons=reasons,
    )


def search(q="", domain="", months=None, path=DB, region=""):
    expanded = focus(q)
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as c:
        docs = {k: json.loads(v) for k, v in c.execute("select * from documents")}
        terms = tokens(expanded).split()
        words = ([w for w in terms if len(w) > 1] or terms)[:100]
        rank = (
            {
                k: 1 / (i + 1)
                for i, (k,) in enumerate(
                    c.execute(
                        "select id from terms where terms match ? order by rank",
                        (" OR ".join('"' + w + '"' for w in words),),
                    )
                )
            }
            if words
            else {}
        )
        model = (
            semantic.encoder()
            if q
            and c.execute("select version from config").fetchone()[0]
            == semantic.VERSION
            else None
        )
        v = (
            model.encode("为这个句子生成表示以用于检索相关文章：" + expanded)
            if model
            else None
        )
        hits = []
        for key, doc, k, a, b, meta, vec in c.execute("select * from chunks"):
            if domain and k != domain or months is not None and not a <= months < b:
                continue
            if key == "NEO" and months is not None and months >= 2:
                continue
            sim = (
                float(model.np.frombuffer(vec, dtype="<f4") @ v) if model and vec else 0
            )
            d = docs[doc]
            if region and d["country"] not in (region, "全球"):
                continue
            x = json.loads(meta)
            tags = {t.lower() for t in x["topic"].split() if len(t) > 1}
            matches = {t for t in tags if t in expanded}
            literal = {
                t for t in expanded.split() if len(t) >= 2 and t in x["content"].lower()
            }
            overlap = sum(w in x["content"].lower() for w in words if len(w) >= 2)
            if q and (
                not expanded
                or ("四联" in expanded and "四联" not in x["content"])
                or not (matches or literal or overlap >= 2 or sim >= 0.78)
            ):
                continue
            score = (
                sim
                + 0.28 * rank.get(key, 0)
                + 0.22 * len(matches)
                + 0.18 * len(literal)
                + 0.04 * min(6, overlap)
            )
            x["citation"] = dict(
                document_id=doc,
                source_url=d["source_url"],
                country=d["country"],
                version=d["version"],
                age_range=[a, b],
                section=x["section"],
                page_number=x.get("page_number"),
                content_hash=d["content_hash"],
                chunk_hash=sha(x["content"].encode()),
            )
            if x["review_status"] in ("REJECTED", "EXPIRED"):
                x["rag_status"] = "已停用"
                if q:
                    continue
            hits.append(dict(x, score=round(score, 4), document=docs[doc]))
        return dict(
            domains={
                k: dict(
                    name=d["name"],
                    count=sum(k in doc["domain"] for doc in docs.values()),
                )
                for k, d in DOM.items()
            },
            documents=len(docs),
            hits=sorted(hits, key=lambda x: -x["score"]),
        )


app = FastAPI(title="小芽 · 文献检索实验室")
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)


@app.get("/")
def page():
    return FileResponse(ROOT / "管理.html", headers={"Cache-Control": "no-store"})


@app.get("/api/kb/search")
def query(
    q: str = Query("", max_length=100),
    domain: str = "",
    region: str = "",
    months: int | None = Query(None, ge=0, lt=156),
):
    if domain and domain not in DOM:
        raise HTTPException(422, "未知知识域")
    return search(q.strip(), domain, months, **({"region": region} if region else {}))


if __name__ == "__main__":
    import uvicorn
    import sys

    print(build(), flush=True)
    if "--build" not in sys.argv:
        uvicorn.run(app, host="127.0.0.1", port=8781, access_log=False)
