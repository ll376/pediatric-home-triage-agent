"""Fail closed on unexpected file types and common secret formats, for every reachable tree."""

import re
import subprocess
import sys
from pathlib import Path


def git(*args):
    return subprocess.check_output(["git", *args])


ref = sys.argv[1] if len(sys.argv) > 1 else "HEAD"
seen = set()
denied = re.compile(
    r"(^|/)(?:AGENTS\.md|models|\.tools|\.runtime|node_modules|dist|.*\.db.*|.*\.sqlite.*|\.env(?!\.example)|uploads|logs|data|real[^/]*|\.venv|__pycache__)(/|$)",
    re.I,
)
secrets = re.compile(
    rb"(?:gh[pousr]_[A-Za-z0-9_]{24,}|github_pat_[\w]{30,}|sk-[A-Za-z0-9_-]{22,}|AKIA[A-Z0-9]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----|https?://[^ /:@\n]+:[^ /\n]+@|Bearer\s+[A-Za-z0-9._-]{18,}|[A-Za-z]:\\Users\\|[\w.-]+@(?:qq|gmail|outlook)\.com|(?<!\d)1[3-9]\d{9}(?!\d))"
)
revisions = git("rev-list", ref).splitlines()
for rev in revisions:
    for line in git("ls-tree", "-rz", rev.decode()).split(b"\0"):
        if not line:
            continue
        meta, name = line.split(b"\t", 1)
        name = name.decode()
        mode, kind, obj = meta.decode().split()
        if denied.search(name) or kind != "blob" or mode not in ["100644", "100755"]:
            raise SystemExit("Review path " + name)
        if Path(name).suffix not in {
            ".py",
            ".ts",
            ".tsx",
            ".mjs",
            ".css",
            ".html",
            ".json",
            ".md",
            ".txt",
            ".in",
            ".cmd",
            ".ps1",
            ".yml",
        } and name not in {".gitignore", ".env.example", "LICENSE"}:
            raise SystemExit("Review extension " + name)
        if obj in seen:
            continue
        value = git("cat-file", "blob", obj)
        value.decode("utf-8")
        if len(value) > 500000 or b"\0" in value or secrets.search(value):
            raise SystemExit("Review content " + name)
        seen.add(obj)
print(f"OK: {len(revisions)} commits, {len(seen)} unique text blobs")
