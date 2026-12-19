import { getLlama, LlamaCompletion } from "node-llama-cpp";
import { createServer } from "node:http";
import { resolve } from "node:path";
import { createHash } from "node:crypto";
import { createReadStream } from "node:fs";
if (process.send) process.once("disconnect", () => process.exit(0));
const id = process.argv[2] || "huatuo3",
  port = Number(process.argv[3] || 18087);
const hashes = {
  huatuo3: "09b02b8142c6456a41c5e913b71258d32e6afe02bec831a31381e1e95b0add28",
  "huatuo-o1":
    "4643521a184cb26df0f7c57da9aead0c632b286a9aff103c9f9dca4dc059abd7",
};
if (!Object.hasOwn(hashes, id)) throw Error("Unknown model");
const modelPath = resolve("models/" + id + ".gguf"),
  hash = createHash("sha256");
for await (const chunk of createReadStream(modelPath)) hash.update(chunk);
if (hash.digest("hex") !== hashes[id])
  throw Error("Weight verification failed");
let engine, model, ctx;
for (const [gpu, gpuLayers] of [
  ["vulkan", "auto"],
  ["vulkan", 18],
  [false, 0],
]) {
  try {
    engine = await getLlama({ gpu, build: "never" });
    model = await engine.loadModel({ modelPath, gpuLayers });
    ctx = await model.createContext({ contextSize: 4096, threads: 6 });
    break;
  } catch (e) {
    console.error("backend unavailable", gpu, gpuLayers, e.name);
    await model?.dispose();
    model = null;
  }
}
if (!ctx) throw Error("No inference backend");
const seq = ctx.getSequence(),
  llm = new LlamaCompletion({ contextSequence: seq });
const info = {
  ready: true,
  actionSchema: 2,
  id,
  gpu: engine.gpu || "CPU",
  layers: model.gpuLayers,
  context: ctx.contextSize,
};
let busy = false;
const choices = {
  symptoms: [
    "无",
    "咳嗽",
    "鼻塞",
    "咽痛",
    "发热",
    "腹泻",
    "腹痛",
    "呕吐",
    "尿痛",
    "喘息",
    "呼吸增快",
  ],
  history: ["待核实", "呼吸病史", "免疫相关", "无相关"],
  ask: ["danger", "breath", "duration", "hydration", "activity", "none"],
  test: [
    "temperature",
    "respiratory_rate",
    "spo2",
    "heart_rate",
    "systolic",
    "diastolic",
    "甲流",
    "乙流",
    "新冠",
    "RSV",
    "none",
  ],
  interpret: ["质量不足", "需复核", "抗原线索", "阴性有限", "信息不足"],
  direction: ["呼吸道感染", "胃肠炎", "尿路感染", "不确定"],
  focus: ["观察", "复核检测", "补充信息", "面诊"],
};
createServer(async (req, res) => {
  res.setHeader("content-type", "application/json");
  res.setHeader("cache-control", "no-store");
  if (req.headers.origin || req.headers.host !== "127.0.0.1:" + port)
    return res.writeHead(403).end();
  if (req.url === "/health") return res.end(JSON.stringify({ ...info, busy }));
  if (req.method !== "POST" || req.url !== "/v1/chat/completions" || busy)
    return res.writeHead(503).end();
  busy = true;
  process.send?.("started");
  try {
    let raw = "";
    req.setEncoding("utf8");
    for await (const b of req) {
      raw += b;
      if (raw.length > 16000) throw Error();
    }
    const { messages, citations, actions } = JSON.parse(raw);
    if (
      !Array.isArray(citations) ||
      citations.length > 24 ||
      !citations.every((x) => /^[A-Za-z0-9_-]{1,22}$/.test(x))
    )
      throw Error();
    const props = Object.fromEntries(
      Object.entries(choices).map(([k, list]) => [
        k,
        k === "symptoms"
          ? { type: "array", items: { enum: list }, minItems: 1, maxItems: 5 }
          : { enum: list },
      ]),
    );
    if (actions !== undefined) {
      if (
        !Array.isArray(actions) ||
        actions.length > 26 ||
        !actions.every(
          (x) =>
            typeof x === "string" &&
            /^(ask|test):[a-z0-9_甲乙流新冠A-Z]{1,24}@[a-zA-Z0-9_]{1,22}$/.test(
              x,
            ) &&
            citations.includes(x.split("@")[1]),
        )
      )
        throw Error("Invalid action menu");
      delete props.ask;
      delete props.test;
      props.action = { enum: [...actions, "none"] };
    }
    props.cite = { enum: [...citations, "none"] };
    const grammar = await engine.createGrammarForJsonSchema({
      type: "object",
      properties: props,
      required: Object.keys(props),
      additionalProperties: false,
    });
    // ChatML generation prompt. Use the answer channel only for constrained decoding.
    const prompt =
      messages
        .map(
          ({ role, content }) =>
            "<|im_start|>" +
            role +
            "\n" +
            content.replaceAll("<|", "") +
            "<|im_end|>\n",
        )
        .join("") +
      "<|im_start|>assistant\n" +
      (id === "huatuo3" ? "<think>\n\n</think>\n\n" : "");
    const tokens = model.tokenize(prompt, true);
    if (tokens.length > 3800) throw Error();
    await seq.clearHistory();
    const start = seq.tokenMeter.usedOutputTokens;
    const content = await llm.generateCompletion(tokens, {
      grammar,
      temperature: 0,
      maxTokens: 200,
    });
    const count = seq.tokenMeter.usedOutputTokens - start;
    res.end(
      JSON.stringify({
        model: id,
        choices: [{ message: { content } }],
        usage: {
          prompt_tokens: tokens.length,
          completion_tokens: count,
          total_tokens: tokens.length + count,
        },
      }),
    );
  } catch (e) {
    console.error("generation error", e.name);
    res.writeHead(422).end();
  } finally {
    busy = false;
    process.send?.("finished");
  }
}).listen(port, "127.0.0.1", () => console.log(JSON.stringify(info)));
