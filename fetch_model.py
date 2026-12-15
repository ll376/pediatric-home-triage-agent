"""Fetch the optional model and engine by ranges, verify before installing."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess, hashlib


def fetch(url, size, sha, path):
    target = Path(path)
    target.parent.mkdir(exist_ok=True)
    check = (
        lambda: target.exists()
        and hashlib.file_digest(target.open("rb"), "sha256").hexdigest() == sha
    )
    if check():
        return
    step = 4 * 1024 * 1024

    def block(start):
        end = min(size, start + step) - 1
        part = target.with_suffix(".part" + str(start))
        if part.exists() and part.stat().st_size == end - start + 1:
            return part
        for _ in range(4):
            result = subprocess.run(
                [
                    "curl.exe",
                    "-fsSL",
                    "--connect-timeout",
                    "12",
                    "--max-time",
                    "90",
                    "-H",
                    "Accept: application/octet-stream",
                    "--range",
                    f"{start}-{end}",
                    url,
                    "-o",
                    str(part),
                ]
            )
            if result.returncode == 0 and part.stat().st_size == end - start + 1:
                return part
        raise RuntimeError("Download failed at " + str(start))

    with ThreadPoolExecutor(6) as pool:
        parts = list(pool.map(block, range(0, size, step)))
    with target.open("wb") as out:
        for part in parts:
            out.write(part.read_bytes())
    if not check():
        raise ValueError("SHA256 mismatch")
    for part in parts:
        part.unlink()
    print(path, "verified", flush=True)


if __name__ == "__main__":
    fetch(
        "https://modelscope.cn/models/Qwen/Qwen3-0.6B-GGUF/resolve/master/Qwen3-0.6B-Q8_0.gguf",
        639446688,
        "9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031",
        "models/qwen3.gguf",
    )
