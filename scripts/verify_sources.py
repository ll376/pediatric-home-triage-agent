"""Check only allowlisted sources. Keep fingerprints and locators, never redistribute original documents."""

import hashlib, io, re, json
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
import httpx
from pypdf import PdfReader
from backend.evidence import DOC, ROWS


class Article(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.suppress = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "nav", "footer"):
            self.suppress += 1
        if tag in ("h1", "h2", "h3", "h4", "p", "li", "tr"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "nav", "footer"):
            self.suppress = max(0, self.suppress - 1)

    def handle_data(self, data):
        if not self.suppress:
            self.parts.append(data)


def fetch(key):
    name, version, region, url = DOC[key]
    out = dict(
        source=key,
        url=url,
        review="人工摘要，需独立审核",
        permission="内存核对，未复制全文，CDC 短引单独核验",
        summaries=[x["id"] for x in ROWS if x["doc"] == key],
    )
    try:
        with httpx.Client(timeout=18, follow_redirects=False) as client:
            r = client.get(url)
            r.raise_for_status()
            if r.content.startswith(b"%PDF"):
                chunks = [
                    p.extract_text() for p in PdfReader(io.BytesIO(r.content)).pages
                ]
            else:
                html = Article()
                html.feed(r.content.decode("utf8", "ignore"))
                chunks = " ".join(html.parts).splitlines()
            clean = [" ".join(x.split()) for x in chunks if len(x.strip()) >= 32]
            if len(clean) < 2:
                raise ValueError()
            out.update(
                sha256=hashlib.sha256(r.content).hexdigest(),
                parsed_sections=len(clean),
                status="已解析，需人工复核",
            )
            if key == "RSV":
                for i, para in enumerate(clean):
                    if next(x["body"] for x in ROWS if x["id"] == "RSV_TEXT") in para:
                        out["locator"] = i
                        out["passage_hash"] = hashlib.sha256(para.encode()).hexdigest()
            if key == "RSV" and not out.get("passage_hash"):
                raise ValueError()
            if key == "KIT":
                assert any("six (6) months" in p for p in clean)
    except Exception as e:
        out.update(status="未能自动核对", error=type(e).__name__)
    return out


if __name__ == "__main__":
    with ThreadPoolExecutor(5) as pool:
        results = list(pool.map(fetch, DOC))
    Path("docs/SOURCES.json").write_text(
        json.dumps(results, indent=2, ensure_ascii=False), encoding="utf8"
    )
    print([(x["source"], x.get("parsed_sections", x.get("error"))) for x in results])
