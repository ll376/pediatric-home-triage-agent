"""Explicit, manual cloud smoke test with a hardcoded synthetic sentence only."""

import os
from backend.evidence import classify, request_label, search

if __name__ == "__main__":
    for text in ["孩子一直咳嗽", "今天拉肚子三次", "下午开始发烧"]:
        if os.getenv("ALLOW_PAID_SYNTHETIC_PROBE") == "yes":
            url = os.environ["CLOUD_URL"]
            assert url.startswith("https://")
            print(
                request_label(
                    url,
                    os.environ["CLOUD_MODEL"],
                    text,
                    ["CN"],
                    os.environ["CLOUD_KEY"],
                )
            )
        else:
            print(classify(text, search(["危险"], 36)))
