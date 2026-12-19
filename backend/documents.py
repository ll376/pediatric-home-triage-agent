"""Bounded local reading only. Document text is never a prompt."""

import json
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path
from fastapi import HTTPException

METRICS = {
    "体温": "temperature",
    "TEMP": "temperature",
    "心率": "heart_rate",
    "HR": "heart_rate",
    "血氧": "spo2",
    "SPO2": "spo2",
    "血氧饱和度": "spo2",
    "呼吸频率": "respiratory_rate",
    "收缩压": "systolic",
    "舒张压": "diastolic",
}


def metric(k):
    return METRICS.get(k.upper())


def extract(text):
    text = unicodedata.normalize("NFKC", text)[:10000]
    lines = [re.sub(r"\s+", "", line) for line in text.splitlines()]
    lines = [
        re.sub(r"(?<=\d)一(?=\d)", "-", re.sub(r"(?<=\d)[·•](?=\d)", ".", x))
        for x in lines
    ]
    hospital = next(
        (
            x[:80].removeprefix("医院:")
            for x in lines
            if re.search("医院|卫生院|Hospital|医疗中心", x, re.I)
        ),
        "",
    )
    when = re.search(r"(20\d\d)[/年.-](\d{1,2})[/月.-](\d{1,2})", "\n".join(lines))
    day = "-".join(v.zfill(2) for v in when.groups()) if when else ""
    rows = []
    for line in lines:
        if (
            not line
            or len(line) > 160
            or re.search("日期|医院|Hospital|电话|编号|姓名|年龄|报告单", line, re.I)
        ):
            continue
        match = re.fullmatch(
            r"([A-Za-z一-龥%()（）-]{1,25}|SpO2)[:=]?([<>]?\d+(?:\.\d+)?|阴性|阳性|无效)([a-zA-Zμ°%/·一-龥^0-9]*?)(?:(?:参考(?:值|范围)?[:]?|\[|\()?([0-9.]+(?:-|~|至|—)[0-9.]+)[\])]?|)",
            line,
            re.I,
        )
        if match:
            name, val, unit, ref = match.groups()
            rows.append(
                dict(name=name, value=val, unit=unit or "", reference=ref or "")
            )
    return dict(hospital=hospital, date=day, rows=rows[:40])


def parse(data):
    try:
        r = subprocess.run(
            [sys.executable, "-I", str(Path(__file__).with_name("parse.py"))],
            input=data,
            capture_output=True,
            timeout=6,
            check=True,
        )
        result = json.loads(r.stdout)
    except (subprocess.SubprocessError, ValueError):
        raise HTTPException(422, "无法安全读取，仅支持普通 PDF、JPG、PNG")
    text = result.get("text", "")
    via = "PDF 文本层"
    if result["format"] != "PDF":
        via = "Windows 本地 OCR"
        if os.name == "nt":
            try:
                p = subprocess.run(
                    [
                        "powershell.exe",
                        "-NonInteractive",
                        "-NoProfile",
                        "-ExecutionPolicy",
                        "Bypass",
                        "-File",
                        str(Path(__file__).with_name("ocr.ps1")),
                    ],
                    input=data,
                    capture_output=True,
                    timeout=14,
                    check=True,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
                text = p.stdout.decode("utf8", "replace")
            except (OSError, subprocess.SubprocessError):
                text = ""
    fields = extract(text)
    return dict(
        format=result["format"],
        method=via,
        excerpt=text[:1600],
        notice="自动提取可能有误，请逐项核对原件。"
        if fields["rows"]
        else "未可靠读取检验项，请核对原件并手动补录。扫描型 PDF 可改传清晰照片。",
        **fields,
    )
