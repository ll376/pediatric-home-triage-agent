"""Offline Chinese BGE v1.5. Only the document matrix is cached, never a query."""

import hashlib
import os
import re
import unicodedata
from pathlib import Path
from functools import lru_cache

FILES = {
    "vocab.txt": (
        "vocab.txt",
        "45bbac6b341c319adc98a532532882e91a9cefc0329aa57bac9ae761c27b291c",
    ),
    "encoder.onnx": (
        "onnx/model_quantized.onnx",
        "15b717c382bcb518ba457b93ea6850ede7f4f1cd8937454aa06972366cd19bcc",
    ),
}
ROOT = Path("models/bge")
VERSION = "75c43b069aac4d136ba6bc1122f995fedcfd2781"


def valid(p, sha):
    return p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest() == sha


class Encoder:
    def __init__(self):
        if not all(valid(ROOT / p, sha) for p, (_, sha) in FILES.items()):
            raise ValueError("missing model")
        import onnxruntime as ort
        import numpy as np

        self.np = np
        opt = ort.SessionOptions()
        opt.intra_op_num_threads = 2
        opt.inter_op_num_threads = 1
        self.net = ort.InferenceSession(
            str(ROOT / "encoder.onnx"), opt, providers=["CPUExecutionProvider"]
        )
        self.ids = {
            t: i
            for i, t in enumerate((ROOT / "vocab.txt").read_text("utf8").splitlines())
        }

    def encode(self, text):
        # Character boundaries for Chinese, greedy WordPiece for Latin units and names.
        tokens = []
        for word in re.findall(
            r"[\u3400-\u9fff]|[a-z0-9]+|[^\s]",
            unicodedata.normalize("NFKC", text).lower(),
        ):
            i = 0
            while i < len(word):
                end = len(word)
                while end > i and ("##" if i else "") + word[i:end] not in self.ids:
                    end -= 1
                if end == i:
                    tokens.append(self.ids["[UNK]"])
                    break
                tokens.append(self.ids[("##" if i else "") + word[i:end]])
                i = end
        x = self.np.array(
            [[self.ids["[CLS]"], *tokens[:254], self.ids["[SEP]"]]], dtype="int64"
        )
        output = self.net.run(
            None,
            dict(
                input_ids=x,
                attention_mask=self.np.ones_like(x),
                token_type_ids=self.np.zeros_like(x),
            ),
        )[0]
        v = output[0, 0] if output.ndim == 3 else output[0]
        return v / max(1e-9, self.np.linalg.norm(v))


@lru_cache(maxsize=1)
def encoder():
    try:
        return Encoder()
    except Exception:
        return None


@lru_cache(maxsize=1)
def matrix(records):
    model = encoder()
    return model.np.stack([model.encode(text) for _, text in records])


def rank(rows, text):
    model = encoder()
    if not model:
        return {}
    records = tuple((r["id"], r["tags"] + " " + r["body"]) for r in rows)
    try:
        scores = matrix(records) @ model.encode(
            "为这个句子生成表示以用于检索相关文章：" + text
        )
        return {r[0]: round(float(score), 5) for r, score in zip(records, scores)}
    except Exception:
        return {}


if __name__ == "__main__":
    import subprocess

    ROOT.mkdir(parents=True, exist_ok=True)
    for name, (url, sha) in FILES.items():
        p = ROOT / name
        if valid(p, sha):
            continue
        for host in ["huggingface.co", "hf-mirror.com"]:
            temp = p.with_suffix(".part")
            subprocess.run(
                [
                    "curl.exe",
                    "--connect-timeout",
                    "6",
                    "--max-time",
                    "100",
                    "-fsSL",
                    f"https://{host}/Xenova/bge-small-zh-v1.5/resolve/{VERSION}/{url}",
                    "-o",
                    str(temp),
                ]
            )
            if not valid(temp, sha) and os.name == "nt":
                # Some Windows networks support WinHTTP but fail TLS with curl.
                subprocess.run([
                    "powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                    f"Invoke-WebRequest -UseBasicParsing -TimeoutSec 100 -Uri https://{host}/Xenova/bge-small-zh-v1.5/resolve/{VERSION}/{url} -OutFile {temp.as_posix()}",
                ])
            if valid(temp, sha):
                temp.replace(p)
                break
        if not valid(p, sha):
            print("No verified BGE file. Using FTS5 and character vectors.")
