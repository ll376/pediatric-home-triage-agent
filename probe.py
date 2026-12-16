"""Local synthetic smoke test, never supplies a cloud credential."""

from backend.provider import info, probe

if __name__ == "__main__":
    print(info(""))
    reply = probe("")
    print(reply)
    if reply["status"] != "成功":
        raise SystemExit(1)
