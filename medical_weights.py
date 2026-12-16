"""Download only verified public GGUF weights. Partial ranges can be resumed."""

import sys
import hashlib
import time
import concurrent.futures
from pathlib import Path
import httpx

models = {
    "huatuo3": (
        "mradermacher/HuatuoGPT-3-8B-GGUF",
        "HuatuoGPT-3-8B.Q4_K_M.gguf",
        5027784416,
        "09b02b8142c6456a41c5e913b71258d32e6afe02bec831a31381e1e95b0add28",
    ),
    "huatuo-o1": (
        "bartowski/HuatuoGPT-o1-7B-GGUF",
        "HuatuoGPT-o1-7B-Q4_K_M.gguf",
        4683074720,
        "4643521a184cb26df0f7c57da9aead0c632b286a9aff103c9f9dca4dc059abd7",
    ),
}


def fetch(name):
    repo, file, size, sha = models[name]
    target = Path("models") / (name + ".gguf")
    target.parent.mkdir(exist_ok=True)

    def verified():
        if not target.exists() or target.stat().st_size != size:
            return False
        with target.open("rb") as fp:
            return hashlib.file_digest(fp, "sha256").hexdigest() == sha

    if verified():
        return
    step = 8 * 1024 * 1024
    with httpx.Client(timeout=60, follow_redirects=True) as c:

        def part(i):
            end = min(i + step, size) - 1
            p = target.with_suffix(".part" + str(i))
            if p.exists() and p.stat().st_size == end - i + 1:
                return p
            for attempt in range(8):
                base = "https://huggingface.co/" + repo + "/resolve/main/"
                if name == "huatuo-o1" and attempt >= 5:
                    base = "https://modelscope.cn/models/" + repo + "/resolve/master/"
                try:
                    r = c.get(base + file, headers={"Range": f"bytes={i}-{end}"})
                    if (
                        r.status_code == 206
                        and r.headers["content-range"] == f"bytes {i}-{end}/{size}"
                        and len(r.content) == end - i + 1
                    ):
                        p.write_bytes(r.content)
                        return p
                except (httpx.HTTPError, KeyError):
                    pass
                time.sleep(attempt + 1)
            raise RuntimeError(f"Range {i} failed")

        with concurrent.futures.ThreadPoolExecutor(12) as pool:
            parts = list(pool.map(part, range(0, size, step)))
    with target.open("wb") as fp:
        for p in parts:
            fp.write(p.read_bytes())
    if not verified():
        raise RuntimeError("Invalid SHA256")
    for p in parts:
        p.unlink()
    print("verified", name, sha)


if __name__ == "__main__":
    fetch(sys.argv[1] if len(sys.argv) > 1 else "huatuo3")
