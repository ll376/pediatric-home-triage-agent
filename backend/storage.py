import os
from pathlib import Path

from sqlalchemy import (
    JSON,
    Column,
    ForeignKey,
    MetaData,
    String,
    Table,
    create_engine,
    delete,
    event,
    insert,
    select,
    update,
)

from .evidence import catalog
from .safety import UNITS

Path(".runtime").mkdir(exist_ok=True)
engine = create_engine(
    "sqlite:///" + os.getenv("TRIAGE_DB", ".runtime/xiaoya-v31.db"),
    connect_args={"check_same_thread": False},
)


@event.listens_for(engine, "connect")
def prepare(db, _):
    db.execute("pragma foreign_keys=on")
    db.execute("pragma secure_delete=on")


meta = MetaData()
kinds = [
    "conditions",
    "allergies",
    "vaccinations",
    "medications",
    "reminders",
    "attachments",
]
event_tables = [
    "health_episodes",
    "symptom_records",
    "vital_measurements",
    "ivd_records",
    "consultation_records",
    "medical_evidence",
    "hospital_reports",
    "clinical_records",
    "recovery_records",
    "followup_tasks",
    "episode_summaries",
    "audit_logs",
]
owned = kinds + [
    "encounters",
    "observations",
    "reports",
    "health_profiles",
    "health_baselines",
    *event_tables,
    "original_files",
]
tables = {}
for name in ["children", "devices", "evidence_sources"] + owned:
    cols = [
        Column("id", String, primary_key=True),
        Column("body", JSON, nullable=False),
    ]
    if name in owned:
        cols.append(
            Column(
                "child_id",
                String,
                ForeignKey("children.id", ondelete="CASCADE"),
                index=True,
                nullable=False,
            )
        )
    tables[name] = Table(name, meta, *cols)
meta.create_all(engine)


def rows(c, name, cid=None, key=None):
    t = tables[name]
    q = select(t.c.body)
    if cid is not None:
        q = q.where(t.c.child_id == cid)
    if key is not None:
        q = q.where(t.c.id == key)
    return list(c.scalars(q))


def put(c, name, key, body, cid=None):
    t = tables[name]
    if rows(c, name, cid, key):
        q = update(t).where(t.c.id == key)
        if cid:
            q = q.where(t.c.child_id == cid)
        c.execute(q.values(body=body))
    else:
        c.execute(
            insert(t).values(id=key, body=body, **({"child_id": cid} if cid else {}))
        )


def remove(c, name, key, cid=None):
    t = tables[name]
    q = delete(t).where(t.c.id == key)
    if cid:
        q = q.where(t.c.child_id == cid)
    return c.execute(q).rowcount


devices = [
    dict(
        id="sim-ivd",
        name="境外四联抗原研究模拟",
        source="simulated",
        min_month=6,
        max_exclusive=156,
        types=["甲流", "乙流", "RSV", "新冠"],
        connected=True,
    ),
    dict(
        id="sim-01",
        name="模拟多参数仪",
        source="simulated",
        min_month=0,
        max_exclusive=156,
        types=list(UNITS),
        connected=True,
    ),
    dict(
        id="sim-junior",
        name="模拟学龄仪",
        source="simulated",
        min_month=72,
        max_exclusive=156,
        types=list(UNITS),
        connected=True,
    ),
    dict(
        id="pending",
        name="真实硬件 · 协议待确认",
        source="device",
        connected=False,
        types=[],
    ),
]
with engine.begin() as c:
    for d in catalog():
        put(c, "evidence_sources", d["id"], d)
    for d in devices:
        put(c, "devices", d["id"], d)


def upgrade():
    # Legacy encounters stay readable as reports. No inferred episodes or healthy baselines.
    meta.create_all(engine)
    with engine.begin() as c:
        for person in rows(c, "children"):
            cid = person["id"]
            if not rows(c, "health_profiles", cid, cid):
                put(
                    c,
                    "health_profiles",
                    cid,
                    dict(child_id=cid, archives=[], profile=person),
                    cid,
                )
        c.exec_driver_sql("PRAGMA user_version=3")


upgrade()
