// Exercise an isolated synthetic server. Never post a model key or a patient record.
import { chromium, expect } from "@playwright/test";
import fs from "node:fs";
const url = process.argv[2] || "http://127.0.0.1:8768/";
if (url !== "http://127.0.0.1:8768/") throw Error("isolated local test only");
const cases = [
  ["安静时呼吸比往常快，刚测体温36.6℃", "建议就医"],
  ["今天咳嗽，呼吸平稳，同班接触甲流", "无法评估"],
  ["昨天拉肚子两次，没发热", "无法评估"],
  ["昨天咳嗽，呼吸正常，接触乙流", "紧急就医"],
];
(async () => {
  const b = await chromium.launch({
    channel: "msedge",
    args: ["--disable-gpu"],
  });
  const out = [];
  try {
    const p = await b.newPage({
      viewport: { width: 1366, height: 900 },
    });
    p.setDefaultTimeout(45000);
    const click = (name) =>
      p.getByRole("button", { name, exact: true }).first().click();
    await p.goto(url, { waitUntil: "networkidle", timeout: 60000 });
    if (await p.getByText("使用示例档案").count()) await click("使用示例档案");
    await p.getByText("芽芽，你好").waitFor();
    for (const [i, [chief, risk]] of cases.entries()) {
      if (i) await click("返回首页");
      await click("我先描述情况");
      const events = [];
      let state;
      for (let turn = 0; turn < 14; turn++) {
        let input,
          button = "发送";
        if (!turn) input = chief;
        else if (state.step === "measure") {
          if (i === 3 && state.measurements.length > 0) input = "突然嘴唇发紫";
          else {
            if (state.request.test_id === "甲流") {
              await p
                .getByRole("combobox", { name: "结果", exact: true })
                .selectOption("阴性");
            }
            button = "提交模拟数据";
          }
        } else if (state.step === "danger")
          input = "没有呼吸困难、嘴唇发紫、抽搐和叫不醒，能正常喝水";
        else
          button =
            state.step === "confirm"
              ? "没有" + state.clarify
              : state.options[0];
        if (input) await p.getByLabel("描述症状").fill(input);
        const [r] = await Promise.all([
          p.waitForResponse(
            (r) =>
              r.request().method() === "POST" &&
              /\/(messages|observations)$/.test(r.url()),
          ),
          click(button),
        ]);
        if (!r.ok()) throw Error("POST " + r.status());
        state = await r.json();
        const row = {
          input: input || button,
          step: state.step,
          request: state.request?.test_id,
          risk: state.risk,
          model: state.model.status,
          action: state.model.action,
          review: state.decisions.at(-1).review,
        };
        events.push(row);
        console.log(i + 1, JSON.stringify(row));
        if (!i && !turn)
          await p
            .getByText(/家长报告.*36.6/)
            .first()
            .waitFor();
        if (state.report) break;
        if (state.step === "measure")
          await expect(p.getByLabel("检测项目")).toHaveValue(
            state.request.test_id,
            { timeout: 18000 },
          );
        else
          await p
            .getByRole("button", { name: state.options[0], exact: true })
            .first()
            .waitFor();
      }
      expect(state.risk).toEqual(risk);
      await p
        .getByRole("heading", { name: risk, exact: true })
        .first()
        .waitFor();
      expect(events.filter((e) => e.model === "成功").length).toBeGreaterThan(
        1,
      );
      if (i === 0) {
        expect(state.report.reported_temperature).toEqual(36.6);
        expect(state.measurements.map((m) => m.type)).toEqual([
          "respiratory_rate",
          "spo2",
        ]);
        expect(events.some((e) => e.step === "duration")).toBeTruthy();
        await p.getByText(/自述体温.*36.6/).waitFor();
      }
      if (i === 1) expect(state.valid["甲流"]).toBe("阴性");
      if (i === 2) expect(state.measurements).toEqual([]);
      if (i === 3) expect(state.model.status).toEqual("未调用");
      expect(
        await p.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      ).toBeTruthy();
      out.push({ chief, events, stop: state.end_reason });
      await p.screenshot({
        path: ".tools/" + "desktop" + "-report-" + i + ".png",
        fullPage: true,
      });
    }
    fs.writeFileSync(
      ".tools/" + "desktop" + "-browser.json",
      JSON.stringify(out, null, 2),
    );
  } finally {
    await b.close();
  }
})().catch((e) => {
  console.error(e.message.replaceAll(url, "[local]"));
  process.exitCode = 1;
});
