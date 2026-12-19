// A blocked native GPU call cannot reliably be cancelled from its own event loop.
// Keep only one child and reload the weights after a stuck generation, never on bad input.
import { fork } from "node:child_process";
import { fileURLToPath } from "node:url";
import { resolve } from "node:path";

export function supervise(spawn, deadline = 55000, log = console.warn) {
  let recovered = false;
  function start() {
    const worker = spawn();
    let timer,
      timeout = false;
    worker.on("message", (message) => {
      if (timeout) return;
      if (message === "started" && !timer) {
        timer = setTimeout(() => {
          timeout = true;
          log("Generation stalled. Stopping the local inference worker.");
          worker.kill("SIGKILL");
        }, deadline);
      } else if (message === "finished") {
        clearTimeout(timer);
        timer = undefined;
        recovered = false;
      }
    });
    worker.once("exit", (code) => {
      clearTimeout(timer);
      if (timeout && !recovered) {
        recovered = true;
        start();
      } else {
        process.exitCode = code ?? 1;
      }
    });
  }
  start();
}

if (resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  supervise(() =>
    fork(new URL("./server.mjs", import.meta.url), process.argv.slice(2), {
      windowsHide: true,
    }),
  );
}
