import { getLlama, LlamaCompletion } from "node-llama-cpp";
import { createServer } from "node:http";
import { resolve } from "node:path";
const llama = await getLlama({ gpu: false, build: "never" });
const model = await llama.loadModel({
  modelPath: resolve("models/qwen3.gguf"),
});
const ctx = await model.createContext({ contextSize: 2048, threads: 6 });
const seq = ctx.getSequence();
const llm = new LlamaCompletion({ contextSequence: seq });
const grammar = await llama.createGrammarForJsonSchema({
  type: "object",
  properties: { topic: { enum: ["呼吸", "发热", "消化", "其他"] } },
  required: ["topic"],
  additionalProperties: false,
});
let busy = false;
createServer(async (req, res) => {
  res.setHeader("Content-Type", "application/json");
  if (req.headers.origin || req.headers.host !== "127.0.0.1:18085")
    return res.writeHead(403).end();
  if (req.url === "/health") return res.end('{"ready":true}');
  if (req.url !== "/v1/chat/completions" || req.method !== "POST" || busy)
    return res.writeHead(503).end();
  busy = true;
  try {
    let raw = "";
    for await (const b of req) {
      raw += b.toString();
      if (raw.length > 8192) throw Error();
    }
    const { messages } = JSON.parse(raw);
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
        .join("") + "<|im_start|>assistant\n<think>\n\n</think>\n\n";
    const tokens = model.tokenize(prompt, true);
    await seq.clearHistory();
    const start = seq.tokenMeter.usedOutputTokens;
    const content = await llm.generateCompletion(tokens, {
      grammar,
      temperature: 0,
      maxTokens: 48,
    });
    const count = seq.tokenMeter.usedOutputTokens - start;
    res.end(
      JSON.stringify({
        choices: [{ message: { content } }],
        usage: {
          prompt_tokens: tokens.length,
          completion_tokens: count,
          total_tokens: tokens.length + count,
        },
      }),
    );
  } catch (e) {
    res.writeHead(422).end();
  } finally {
    busy = false;
  }
}).listen(18085, "127.0.0.1", () => console.log("Qwen3-0.6B Q8_0 ready"));
