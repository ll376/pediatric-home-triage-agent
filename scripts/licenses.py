import json
from collections import Counter
from importlib.metadata import metadata
from pathlib import Path

items = []
for f in ("package-lock.json", "inference/package-lock.json"):
    for k, x in json.loads(Path(f).read_text("utf8"))["packages"].items():
        if not k:
            continue
        items.append(
            (
                f.split("-")[0],
                k.split("node_modules/")[-1],
                x.get("version"),
                x.get("license", "REVIEW"),
            )
        )
for line in Path("requirements.txt").read_text().splitlines():
    name, version = line.partition(";")[0].strip().split("==")
    m = metadata(name)
    lic = (
        m.get("License-Expression")
        or m.get("License")
        or next(
            (
                x.split("::")[-1]
                for x in m.get_all("Classifier", [])
                if x.startswith("License ::")
            ),
            "REVIEW",
        )
    )
    items.append(("python", name, version, lic.strip().splitlines()[0][:100]))
print(Counter(x[-1] for x in items))
print([i for i in items if i[-1] == "REVIEW"])
Path("docs/DEPENDENCIES.md").write_text(
    "# 锁文件与安装元数据中的许可声明\n\n含可选平台包。以各上游原始许可证及通知为准。未将依赖或权重复制到仓库。\n\n来源 | 包 | 版本 | 许可声明\n---|---|---|---\n"
    + "\n".join(" | ".join(row) for row in sorted(items))
    + "\n",
    "utf8",
)
