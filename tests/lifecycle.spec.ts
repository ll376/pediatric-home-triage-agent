import { test, expect, Page } from "@playwright/test";
const live = !!process.env.LIVE_V3;
const click = (p: Page, name: string) =>
  p
    .getByRole("button", { name, exact: true })
    .first()
    .click({ timeout: 65000 });
const init = async (p: Page) => {
  await p.goto(process.env.LIVE_V3==="demo" ? "http://127.0.0.1:8773/" : live ? "http://127.0.0.1:8774/" : "/");
  await expect(p.getByRole("button", { name: "我先描述情况" })).toBeEnabled({
    timeout: 30000,
  });
  if (await p.getByText("使用示例档案").count()) await click(p, "使用示例档案");
  await expect(p.getByText("芽芽，你好")).toBeVisible();
};
const fits = async (p: Page) =>
  expect(
    await p.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth + 1,
    ),
  ).toBeTruthy();
async function lab(p: Page) {
  const url = await p.evaluate(() => {
    const canvas = document.createElement("canvas");
    canvas.width = 1180;
    canvas.height = 680;
    const c = canvas.getContext("2d")!;
    c.fillStyle = "white";
    c.fillRect(0, 0, canvas.width, canvas.height);
    c.fillStyle = "black";
    c.font = "46px Microsoft YaHei";
    [
      "小芽合成医院",
      "检查日期 2026-11-10",
      "体温 36.6 ℃",
      "心率 98 bpm",
      "血氧 98 %",
      "CRP 3.4 mg/L 参考范围 0-8",
    ].forEach((v, i) => c.fillText(v, 80, 75 + 100 * i));
    return canvas.toDataURL();
  });
  await p
    .getByLabel("选择医院报告")
    .setInputFiles({
      name: "synthetic.png",
      mimeType: "image/png",
      buffer: Buffer.from(url.split(",")[1], "base64"),
    });
  await click(p, "读取报告");
  await expect(p.getByLabel("医院名称")).toBeVisible({ timeout: 30000 });
  await p.getByLabel("医院名称").fill("小芽合成医院");
  await p.getByLabel("检查日期").fill("2026-11-10");
  const rows = await p.locator(".labline").count();
  console.log("OCR rows", rows);
  if (!rows) await click(p, "补充检验项");
  if (live) expect(rows).toBeGreaterThan(0);
  const vals = [
    ["体温", "36.6", "°C", ""],
    ["心率", "98", "bpm", ""],
    ["血氧", "98", "%", ""],
    ["CRP", "3.4", "mg/L", "0-8"],
  ];
  for (let i = 0; i < Math.max(rows, 1); i++) {
    if (i >= vals.length) throw Error("unexpected extraction count");
    for (const [j, v] of vals[i].entries())
      await p.locator(".labline").nth(i).locator("input").nth(j).fill(v);
  }
  await p
    .getByLabel("医生建议（按原件核对）")
    .fill("记录症状变化和饮水情况，按预约复诊");
  await p.getByLabel("孩子现在的情况").fill("精神好，能喝水");
  await p.getByLabel(/已逐项核对/).check();
  await fits(p);
  await click(p, "确认并重新评估");
}
test("全周期 · 检测先行、抗原、就诊、医院核实、追踪、归档", async ({
  page: p,
}) => {
  test.setTimeout(live ? 360000 : 120000);
  await p.setViewportSize({ width: live ? 1360 : 390, height: 880 });
  const follow: string[] = [];
  if (live) p.on("response", async (r) => {
    if (r.request().method() !== "POST" || !r.url().includes("/episodes/") || !r.ok()) return;
    const data = await r.json().catch(()=>null);
    const log = data?.audit_logs?.at(-1);
    if (log?.kind !== "康复观察重点复核") return;
    const row = data.episode.review_model;
    if (row) {
      follow.push(row.status);
      console.log("Follow-up", log.sequence, row.status, row.selected, log.model.ms, log.model.tokens);
    }
  });
  await init(p);
  await fits(p);
  await p.screenshot({
    path: ".tools/v3-home-" + (live ? "live" : "mobile") + ".png",
    fullPage: true,
  });
  const trace: any[] = [];
  const action = async (button: string) => {
    const [res] = await Promise.all([
      p.waitForResponse(
        (r) =>
          r.request().method() === "POST" &&
          /\/(messages|observations)$/.test(r.url()),
        { timeout: 70000 },
      ),
      click(p, button),
    ]);
    expect(res.ok()).toBe(true);
    const s = await res.json();
    trace.push({
      step: s.step,
      revision: s.revision,
      model: s.model.status,
      action: s.model.action,
      ms: s.model.ms,
      tokens: s.model.tokens,
      request: s.request?.test_id,
      risk: s.risk,
    });
    console.log("Event", JSON.stringify(trace.at(-1)));
    return s;
  };
  await click(p, "我先做检测");
  await p.getByLabel("检测项目").selectOption("temperature");
  await p.getByLabel("结果 °C").fill("36.6");
  let s = await action("提交模拟数据");
  const eid = s.id;
  expect(s.valid.temperature).toBe(36.6);
  await p.getByLabel("描述症状").fill("昨天开始咳嗽，呼吸正常，同班接触甲流");
  s = await action("发送");
  for (let j = 0; j < 12 && !s.report; j++) {
    if (s.step === "measure") {
      expect(s.request.test_id).not.toBe("temperature");
      await expect(p.getByLabel("检测项目")).toHaveValue(s.request.test_id);
      if (s.request.test_id === "甲流") {
        await p
          .getByRole("combobox", { name: "结果", exact: true })
          .selectOption("阳性");
        await fits(p);
      }
      s = await action("提交模拟数据");
    } else {
      s = await action(
        s.step === "confirm" ? "没有" + s.clarify : s.options[0],
      );
    }
  }
  expect(s.id).toEqual(eid);
  expect(s.valid["甲流"]).toBe("阳性");
  expect(s.risk).toBe("建议就医");
  if (live)
    expect(trace.filter((x) => x.model === "成功").length).toBeGreaterThan(2);
  await click(p, "查看健康事件");
  await click(p, "我已就医，补充报告");
  await lab(p);
  await p.getByLabel("症状变化", { exact: true }).fill("咳嗽减轻，体温36.7℃");
  await p.getByLabel("精神状态", { exact: true }).fill("精神正常");
  await p.getByLabel("饮水", { exact: true }).fill("喝水正常");
  await click(p, "记录并评估变化");
  await expect(p.getByText(/下次请补充/)).toBeVisible({timeout:65000});
  if (live) await expect.poll(()=>follow.filter(x=>x==="成功").length).toBe(2);
  await fits(p);
  await p.screenshot({
    path: ".tools/v3-care-" + (live ? "live" : "mobile") + ".png",
    fullPage: true,
  });
  await click(p, "暂停");
  await click(p, "恢复");
  await p.getByLabel(/由我确认孩子/).check();
  await click(p, "确认恢复");
  await click(p, "归档并更新健康档案");
  await expect(p.getByText("完整健康事件报告")).toBeVisible();
  await fits(p);
  await p.reload();
  await expect(p.getByText("芽芽，你好")).toBeVisible();
  await p.locator("button.line").filter({ hasText: "已归档" }).first().click();
  await expect(p.getByText("完整健康事件报告")).toBeVisible();
  await expect(p.getByText(/家长已确认恢复/)).toBeVisible();
  await p.screenshot({
    path: ".tools/v3-archive-" + (live ? "live" : "mobile") + ".png",
    fullPage: true,
  });
});
test("入口切换保留既往对话和检验结果", async ({ page: p }) => {
  test.skip(live);
  await init(p);
  await click(p, "新建健康事件");
  await click(p, "咳嗽");
  await click(p, "切换到检测");
  await p.getByLabel("检测项目").selectOption("spo2");
  await click(p, "提交模拟数据");
  await expect(p.getByText("咳嗽", { exact: true }).first()).toBeVisible();
  await click(p, "切换到检测");
  await click(p, "切换到描述");
  await click(p, "均无，能喝下");
  await click(p, "呼吸如常");
  await click(p, "今天开始");
  await click(p, "没有接触");
  await expect(p.getByLabel("检测项目")).toHaveValue("respiratory_rate");
  await click(p, "提交模拟数据");
  await expect(p.getByRole("heading", { name: "无法评估" })).toBeVisible();
});
