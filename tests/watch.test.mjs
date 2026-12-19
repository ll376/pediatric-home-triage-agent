import { test } from "node:test";
import { EventEmitter } from "node:events";
import assert from "node:assert/strict";
import { setTimeout as wait } from "node:timers/promises";
import { supervise } from "../inference/watch.mjs";

function makePool() {
  const workers = [];
  supervise(
    () => {
      const child = new EventEmitter();
      child.kill = (signal) => {
        assert.equal(signal, "SIGKILL");
        child.emit("exit", null);
      };
      workers.push(child);
      return child;
    },
    15,
    () => {},
  );
  return workers;
}
test("a completed generation clears the deadline and idle time is unrestricted", async () => {
  const workers = makePool();
  workers[0].emit("message", "started");
  workers[0].emit("message", "finished");
  await wait(50);
  assert.equal(workers.length, 1);
});
test("a stalled generation is replaced after exit; consecutive stalls stop the loop", async () => {
  const previous = process.exitCode;
  try {
    const workers = makePool();
    workers[0].emit("message", "started");
    await wait(50);
    assert.equal(workers.length, 2);
    workers[1].emit("message", "started");
    await wait(50);
    assert.equal(workers.length, 2);
    assert.equal(process.exitCode, 1);
  } finally {
    process.exitCode = previous;
  }
});
test("a startup failure is not retried", () => {
  const previous = process.exitCode;
  try {
    const workers = makePool();
    workers[0].emit("exit", 2);
    assert.equal(workers.length, 1);
    assert.equal(process.exitCode, 2);
  } finally {
    process.exitCode = previous;
  }
});
