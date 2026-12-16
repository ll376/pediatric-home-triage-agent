"""Open the default browser only after Uvicorn binds the loopback socket."""

import asyncio
import logging
import sys
import webbrowser

import uvicorn


def open_browser():
    try:
        if webbrowser.open("http://127.0.0.1:8767/"):
            return
    except Exception:
        pass
    logging.getLogger("uvicorn.error").warning(
        "Could not open a browser. Open http://127.0.0.1:8767/ manually."
    )


class LocalServer(uvicorn.Server):
    async def startup(self, sockets=None):
        await super().startup(sockets)
        if self.started and "--no-browser" not in sys.argv:
            asyncio.get_running_loop().run_in_executor(None, open_browser)


if __name__ == "__main__":
    LocalServer(
        uvicorn.Config(
            "backend.main:app", host="127.0.0.1", port=8767, access_log=False
        )
    ).run()
