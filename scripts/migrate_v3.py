"""One-way SQLite snapshot. Never alter a source database, or replace an existing V3.1."""

import os
import sqlite3
from pathlib import Path


def migrate():
    root = Path(".runtime")
    root.mkdir(exist_ok=True)
    old = root / "xiaoya-v3.db"
    if not old.exists():
        old = root / "xiaoya-v2.db"
    target = Path(os.getenv("TRIAGE_DB", root / "xiaoya-v31.db"))
    if target.resolve() == old.resolve():
        raise ValueError("Use a new V3 target")
    if not target.exists() and old.exists() and not os.getenv("TRIAGE_DB"):
        import tempfile

        with tempfile.NamedTemporaryFile(dir=root, suffix=".db", delete=False) as f:
            tmp = Path(f.name)
        try:
            src = sqlite3.connect(old.resolve().as_uri() + "?mode=ro", uri=True)
            dst = sqlite3.connect(tmp)
            try:
                src.backup(dst)
                if dst.execute("pragma quick_check").fetchone() != ("ok",):
                    raise ValueError("Backup check failed")
            finally:
                src.close()
                dst.close()
            tmp.rename(target) if os.name == "nt" else os.link(tmp, target)
        finally:
            tmp.unlink(missing_ok=True)
    from backend import storage

    storage.upgrade()
    with storage.engine.connect() as c:
        print(
            "V3.1 DB",
            c.exec_driver_sql("pragma quick_check").scalar(),
            len(storage.tables),
            "tables",
        )
    storage.engine.dispose()


if __name__ == "__main__":
    migrate()
