import { test, expect, Page } from "@playwright/test";
const click = async (p: Page, name: string) =>
  p.getByRole("button", { name, exact: true }).first().click({ timeout: 6000 });
const start = async (p: Page) => {
  await p.goto("/", { waitUntil: "networkidle" });
  await expect(p.getByText("健康概览")).toBeVisible();
  if (await p.getByText("使用示例档案").count()) await click(p, "使用示例档案");
  await expect(p.getByText("芽芽，你好")).toBeVisible();
};
for (const width of [1366, 390]) {
  test("案例问诊与检测 " + width, async ({ page: p }) => {
    await p.setViewportSize({ width, height: 900 });
    await start(p);
    await p.screenshot({
      path: ".tools/home" + width + ".png",
      fullPage: true,
    });
    const fits = async () =>
      expect(
        await p.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      ).toBe(true);
    await fits();
    for (const label of [
      "开始预检",
      "咳嗽",
      "均无，能喝下",
      "呼吸如常",
      "今天开始",
      "提交模拟数据",
      "提交模拟数据",
    ])
      await click(p, label);
    await expect(p.getByRole("heading", { name: "无法评估" })).toBeVisible();
    await fits();
    for (const label of [
      "返回首页",
      "开始预检",
      "腹泻或呕吐",
      "均无，能喝下",
      "饮水尿量正常，无上述异常",
      "今天开始",
      "提交模拟数据",
    ])
      await click(p, label);
    await expect(p.getByText("消化相关症状，病因未定")).toBeVisible();
    for (const label of [
      "返回首页",
      "开始预检",
      "发热",
      "均无，能喝下",
      "今天开始",
      "已核对，全绿且如常",
      "提交模拟数据",
    ])
      await click(p, label);
    await expect(
      p.getByRole("heading", { name: "居家观察", exact: true }),
    ).toBeVisible();
    await click(p, "返回首页");
    await click(p, "开始预检");
    await p.getByLabel("描述症状").fill("刚刚呼吸困难，嘴唇发紫");
    await click(p, "发送");
    await expect(p.getByRole("heading", { name: "紧急就医" })).toBeVisible();
    await expect(
      p.getByText("立即拨打 120 或就近急诊，不要等待检测。", { exact: true }),
    ).toBeVisible();
    await fits();
    await click(p, "健康档案");
    await expect(p.getByText("测量趋势")).toBeVisible();
    await fits();
  });
}
test("访客退出、页面清除", async ({ page: p }) => {
  await start(p);
  await click(p, "访客模式");
  await p.getByLabel("出生日期").fill("2023-04-05");
  await click(p, "进入访客模式");
  await click(p, "开始预检");
  await click(p, "咳嗽");
  await click(p, "有危险信号");
  await expect(p.getByRole("heading", { name: "紧急就医" })).toBeVisible();
  await click(p, "退出访客并清除");
  await expect(p.getByText("芽芽，你好")).toBeVisible();
  expect(
    await p.evaluate(() => [
      localStorage.length,
      sessionStorage.length,
      document.cookie,
    ]),
  ).toEqual([0, 0, ""]);
});
test("独立模拟面板与断线", async ({ page: p }) => {
  await start(p);
  await click(p, "模拟面板");
  await click(p, "开始模拟检测");
  await p.locator("select").nth(2).selectOption("offline");
  await click(p, "提交模拟数据");
  await expect(p.getByRole("alert")).toContainText("未连接");
  await p.locator("select").nth(2).selectOption("sim-01");
  await click(p, "提交模拟数据");
  await expect(p.getByRole("heading", { name: "无法评估" })).toBeVisible();
});
