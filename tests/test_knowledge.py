import json
import zipfile
import sqlite3
from contextlib import closing
from fastapi.testclient import TestClient
from knowledge_base import library as kb
from test_lifecycle import synthetic_pdf, cleanup_engine as cleanup_engine
import pytest


@pytest.fixture
def meta():
    return dict(kb.load(kb.ROOT / "02_来源登记/文献模板.json"), rights_confirmed=True)


@pytest.mark.parametrize("ext", ["pdf", "docx", "html", "md"])
def test_format(tmp_path, meta, ext):
    p = tmp_path / ("sample." + ext)
    p.with_suffix(".json").write_text(json.dumps(meta))
    if ext == "pdf":
        p.write_bytes(synthetic_pdf())
    if ext == "docx":
        with zipfile.ZipFile(p, "w") as z:
            z.writestr(
                "word/document.xml",
                '<w:document xmlns:w="urn:w"><w:body><w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>标题</w:t></w:r></w:p><w:p><w:r><w:t>正文测试</w:t></w:r></w:p></w:body></w:document>',
            )
    if ext == "md":
        p.write_text("# 标题\n正文测试\n正文测试\n" + "甲" * 400, "utf8")
    if ext == "html":
        p.write_text("<h1>标题</h1><script>bad</script><p>正文测试</p>", "utf8")
    d, parts = kb.parse(p, "02")
    assert d["review_status"] == "EXTRACTED" and all(
        x["locations"] and len(x["content"]) <= 180 for x in parts
    )
    if ext == "pdf":
        assert parts[0]["page_number"] == 1 and "Hospital" in parts[0]["content"]
    else:
        assert (
            parts[-1]["section"] == "标题"
            and "正文测试" in str(parts)
            and "bad" not in str(parts)
        )
    if ext == "md":
        assert len(parts[1]["locations"]) == 2


def test_rights(tmp_path, meta):
    p = tmp_path / "file.md"
    p.write_text("test")
    for override in [
        dict(rights_confirmed=False),
        dict(age_range=[4, 2]),
        dict(disease_category=["a", "b"]),
    ]:
        p.with_suffix(".json").write_text(json.dumps({**meta, **override}))
        with pytest.raises(ValueError):
            kb.parse(p, "02")


def test_library(tmp_path, monkeypatch, meta):
    original = kb.ROOT
    base = tmp_path / "knowledge_base"
    (tmp_path / "reports").mkdir()
    (tmp_path / "reports/sources.json").write_bytes(
        (original.parent / "reports/sources.json").read_bytes()
    )
    folder = base / "03_文献/02_呼吸系统"
    folder.mkdir(parents=True)
    p = folder / "demo.md"
    p.write_text("合成记录测试", "utf8")
    p.with_suffix(".json").write_text(json.dumps(meta))
    monkeypatch.setattr(kb, "ROOT", base)
    monkeypatch.setattr(kb.semantic, "encoder", lambda: None)
    db = base / "test.db"
    assert kb.build(db) == (23, 40, False)
    assert (
        kb.search("合成记录测试", "02", 36, db)["hits"][0]["document"]["review_status"]
        == "PENDING_REVIEW"
    )
    review = base / "05_专业审核"
    review.mkdir()
    file = review / "EXAMPLE-01.json"
    record = dict(
        document_id="EXAMPLE-01",
        version="1",
        content_hash=kb.sha(p.read_bytes()),
        review_status="REJECTED",
        reviewer="合成测试",
        review_date="2026-01-01",
    )
    file.write_text(json.dumps(record))
    kb.build(db)
    assert not kb.search("合成记录测试", "02", 36, db)["hits"]
    with closing(sqlite3.connect(db)) as c:
        assert not c.execute(
            "select 1 from terms where id like 'EXAMPLE-01-%'"
        ).fetchall()
    record["review_status"] = "APPROVED"
    file.write_text(json.dumps(record))
    with pytest.raises(ValueError):
        kb.build(db)
    record["review_status"] = "EXPIRED"
    file.write_text(json.dumps(record))
    kb.build(db)
    assert not kb.search("合成记录测试", "02", 36, db)["hits"]
    p.write_text("updated")
    with pytest.raises(ValueError):
        kb.build(db)
    assert len(kb.search(path=db)["hits"]) == 40


def test_api(tmp_path, monkeypatch):
    db = tmp_path / "test.db"
    n, m, bge = kb.build(db)
    with closing(sqlite3.connect(db)) as c:
        assert c.execute("select count(*) from terms").fetchone()[0] == m
        assert c.execute("select count(embedding) from chunks").fetchone()[0] == (
            m if bge else 0
        )
    original = kb.search
    monkeypatch.setattr(kb, "search", lambda *args: original(*args, path=db))
    with TestClient(kb.app) as c:
        assert c.get("/").status_code == 200
        for q in kb.load(kb.ROOT / "07_检索评测/查询.json"):
            result = c.get("/api/kb/search", params=dict(q=q, months=108)).json()
            assert len(result["domains"]) == 8 and result["hits"]
            assert all(
                x["age_range"][0] <= 108 < x["age_range"][1] and not x["production"]
                for x in result["hits"]
            )
        assert c.get("/api/kb/search?months=156").status_code == 422
        assert c.get("/api/kb/search?domain=09").status_code == 422


def test_research_only(tmp_path):
    db = tmp_path / "research.db"
    kb.build(db)
    assert not kb.search("没有发热也没有咳嗽", path=db)["hits"]
    assert "腹泻" in kb.focus("没有发热但拉稀")
    assert "发热" not in kb.focus("没有发热但拉稀")
    hits = kb.search("发热", months=1, path=db, region="中国大陆")["hits"]
    assert hits and all(x["citation"]["country"] in ("中国大陆", "全球") for x in hits)
    for x in hits:
        assert x["citation"]["chunk_hash"] == kb.sha(x["content"].encode())
        assert not kb.prepare_import(x)["allowed"]
        assert x["citation"]["version"] and x["citation"]["section"]


def test_gold():
    docs = kb.load(kb.ROOT.parent / "reports/sources.json")
    ids = {x["chunk_id"] for x in docs["chunks"]}
    for t in kb.load(kb.ROOT / "07_检索评测/金标.json"):
        assert t["answer"] and set(t["expected"]).isdisjoint(t["forbidden"])
        assert set(t["expected"] + t["forbidden"]) == ids


def test_audited_snapshot():
    audit = kb.load(kb.ROOT / "08_报告/逐项审计.json")
    old = kb.load(kb.ROOT.parent / "reports/sources.json")
    assert len(audit["文献"]) == len(old["documents"]) == 22
    parts = {x["chunk_id"]: x for x in old["chunks"]}
    assert len(audit["片段"]) == len(parts) == 39
    for row in audit["文献"]:
        doc = old["documents"][row["编号"]]
        digest = kb.sha(
            "\n".join(
                x["content"] for x in parts.values() if x["document_id"] == row["编号"]
            ).encode()
        )
        assert row["本地拼接指纹复算一致"] == doc["content_hash"] == digest
        assert row["登记网址"] == doc["source_url"]
        assert not row["允许自动转载"]
    for row in audit["片段"]:
        part = parts[row["编号"]]
        assert row["指纹"] == kb.sha(part["content"].encode())
        assert row["月龄"] == part["age_range"]
        assert row["文献"] == part["document_id"]
