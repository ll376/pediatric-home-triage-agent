import { test, expect, Page } from "@playwright/test";
const click = async (p: Page, name: string) =>
  p.getByRole("button", { name, exact: true }).first().click({ timeout: 6000 });
const start = async (p: Page) => {
  await p.goto("/", { waitUntil: "networkidle" });
  await expect(p.getByText("健康概览")).toBeVisible();
  await expect(p.getByRole("button", { name: "我先描述情况" })).toBeEnabled({
    timeout: 15000,
  });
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
    for (const label of ["我先描述情况","咳嗽","呼吸如常","精神正常","今天开始","没有发热","干咳"])
      await click(p,label);
    await expect(p.getByRole("heading",{name:"无法评估"})).toBeVisible();
    await fits();
    for(const label of ["返回首页","我先描述情况","腹泻","能喝水","尿量正常","没有血便","1次","精神正常"])
      await click(p,label);
    await expect(p.getByText("消化相关症状，病因未定")).toBeVisible();
    for(const label of ["返回首页","我先描述情况"])await click(p,label);
    await p.getByLabel("描述症状").fill("今天发热，精神饮水尿量都正常，没有呼吸困难、发紫、抽搐或叫不醒，能喝水，精神正常，呼吸如常");
    await click(p,"发送");
    await click(p,"提交模拟数据");
    await expect(p.getByRole("heading",{name:"居家观察",exact:true})).toBeVisible();
    await click(p, "返回首页");
    await click(p, "我先描述情况");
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
  await click(p, "我先描述情况");
  await click(p, "咳嗽");
  await click(p, "呼吸费力");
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
test("动态抗原任务、适用限制与阴性报告", async ({ page: p }) => {
  await start(p);
  await click(p, "我先描述情况");
  await p.getByLabel("描述症状").fill("昨天干咳，呼吸正常，同班接触甲流，精神好，没有发热");
  await click(p, "发送");
  for (const name of ["甲流抗原"]) {
    await expect(p.getByRole("heading", { name, exact: true })).toBeVisible();
    if (name === "甲流抗原") {
      await expect(p.getByLabel("试剂名称")).toHaveValue(/Flowflex/);
      await p
        .getByRole("combobox", { name: "结果", exact: true })
        .selectOption("阴性");
      await p.screenshot({ path: ".tools/ivd.png", fullPage: true });
    }
    await click(p, "提交模拟数据");
  }
  await expect(p.getByRole("heading", { name: "无法评估" })).toBeVisible();
  await expect(p.getByText("未检出甲流抗原", { exact: false })).toBeVisible();
});
test("知识库检索与模型凭据界面", async ({ page: p }) => {
  await start(p);
  await click(p, "设置");
  await expect(p.getByText("索引可用")).toBeVisible({ timeout: 10000 });
  await p.getByLabel("检索内容").fill("RSV");
  await click(p, "检索证据");
  await expect(p.getByText(/KIT · FDA/)).toBeVisible();
  await p.getByLabel("提供商").selectOption("openai");
  const key = p.getByLabel("API Key");
  await key.fill("synthetic-input-only");
  await expect(key).toHaveAttribute("type", "password");
  await click(p, "显示密钥");
  await expect(key).toHaveAttribute("type", "text");
  await click(p, "隐藏密钥");
  await click(p, "删除密钥并恢复本机");
  await expect(key).toHaveCount(0, { timeout: 9000 });
  await expect(p.getByLabel("提供商")).toHaveValue("local");
});
test("手机端边测边问与临时缺设备", async ({ page: p }) => {
  await p.setViewportSize({ width: 375, height: 812 });
  await start(p);
  await click(p, "我先描述情况");
  await p.getByLabel("描述症状").fill("发热伴咳嗽");
  await click(p, "发送");
  for(const label of ["呼吸如常","精神正常","能喝水","今天开始"])await click(p,label);
  await expect(
    p.getByRole("heading", { name: "体温", exact: true }),
  ).toBeVisible();
  await click(p, "提交模拟数据");
  await click(p, "干咳");
  await click(p, "暂缺此项，继续评估");
  await expect(p.getByRole("heading", { name: "血氧饱和度" })).toBeVisible();
  await p.getByLabel("描述症状").fill("现在晕倒了");
  await click(p, "发送");
  await expect(p.getByRole("heading", { name: "紧急就医" })).toBeVisible();
  expect(
    await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
  ).toBe(true);
});

test("呼吸增快、家长体温与补问病程", async ({ page: p }) => {
  await start(p);
  await click(p, "我先描述情况");
  await p.getByLabel("描述症状").fill("安静时呼吸加快，刚测体温36.6℃");
  await click(p, "发送");
  await expect(p.getByText(/家长报告.*体温.*36.6/)).toBeVisible();
  await p
    .getByLabel("描述症状")
    .fill("没有呼吸困难、发紫、抽搐或叫不醒，能喝水，精神正常");
  await click(p, "发送");

  for (const name of ["呼吸频率", "血氧饱和度"]) {
    await expect(p.getByRole("heading", { name, exact: true })).toBeVisible();
    await click(p, "提交模拟数据");
  }
  await expect(p.getByText(/最早是什么时候开始/).last()).toBeVisible();
  await click(p, "今天开始");
  await expect(p.getByRole("heading", { name: "建议就医" })).toBeVisible();
  await expect(p.getByText(/自述体温.*36.6/)).toBeVisible();
});
test("专业模拟血压读数成对提交", async ({ page: p }) => {
  await start(p);
  await click(p, "单项检测");
  await p.getByLabel("检测项目").selectOption("systolic");
  await click(p, "提交模拟数据");
  await expect(p.getByLabel("检测项目")).toHaveValue("diastolic");
  await click(p, "提交模拟数据");
  await expect(p.getByRole("heading", { name: "无法评估" })).toBeVisible();
});

test("体验中心创建合成档案，正常界面隐藏研发入口",async({page:p})=>{
 await start(p);
 await p.getByText(/合成病例体验中心/).click();
 await click(p,"11 岁半 · 咳嗽");
 await expect(p.getByRole("heading",{name:/安静休息/})).toBeVisible();
 await expect(p.getByText(/功能受限/)).toBeVisible();
 await expect(p.getByText(/研发核对/)).toHaveCount(0);
 await click(p,"呼吸如常");
 await expect(p.getByRole("button",{name:"呼吸如常"})).toHaveCount(0);
});
