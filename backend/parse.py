"""Short-lived child process. Extract a small set of candidates only."""

import io
import json
import re
import sys
import warnings

from PIL import Image
from pypdf import PdfReader

warnings.simplefilter("error")
raw = sys.stdin.buffer.read()
try:
    if raw.startswith(b"%PDF-"):
        if re.search(
            rb"/(?:JavaScript|JS|Launch|OpenAction|EmbeddedFile|RichMedia|AA|XFA)\b|#[0-9A-Fa-f]{2}",
            raw,
        ):
            raise ValueError()
        pdf = PdfReader(io.BytesIO(raw), strict=True)
        if pdf.is_encrypted or len(pdf.pages) > 4:
            raise ValueError()
        text = "\n".join(p.extract_text() for p in pdf.pages)
        result = {
            "format": "PDF",
            "text": text[:10000],
            "values": re.findall(
                r"(?:体温|TEMP|SpO2|心率|HR)\s*[:：]?\s*\d{1,3}(?:\.\d)?", text, re.I
            )[:12],
        }
    else:
        Image.MAX_IMAGE_PIXELS = 8000000
        img = Image.open(io.BytesIO(raw), formats=["JPEG", "PNG"])
        img.verify()
        if not img.size[0] or not img.size[1]:
            raise ValueError()
        Image.open(io.BytesIO(raw), formats=["JPEG", "PNG"]).load()
        result = {"format": img.format, "size": img.size, "values": []}
    print(json.dumps(result))
except Exception:
    sys.exit(1)
