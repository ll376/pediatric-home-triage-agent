import React, { useEffect, useState } from "react";
import { Database, BrainCircuit, ShieldCheck } from "lucide-react";
type Row = Record<string, any>;
export function Console({ api, run, busy }: Row) {
  const [data, set] = useState<Row>({}),
    [draft, edit] = useState<Row>({ provider: "local" }),
    [secret, key] = useState(""),
    [show, toggle] = useState(false),
    [reply, test] = useState<Row>({}),
    [kb, load] = useState<Row>({}),
    [term, query] = useState("咳嗽"),
    [months, age] = useState(36);
  const put = (values: Row) => edit({ ...draft, ...values });
  const apply = (v: Row) => {
    set(v);
    edit({
      provider: v.provider,
      base: v.base,
      name: v.name,
      budget: v.budget,
      rate: v.rate,
      consent: v.consent,
    });
    key("");
    toggle(false);
  };
  const search = async () =>
    load(
      await api(
        "/knowledge?months=" + months + "&q=" + encodeURIComponent(term),
      ),
    );
  useEffect(() => {
    run(async () => {
      await search();
      apply(await api("/model"));
    });
  }, []);
  return (
    <>
      <section className="box">
        <div className="between">
          <h2>
            <BrainCircuit />
            模型与 API
          </h2>
          <span className="tag">{data.ready ? "已连接" : "未连接"}</span>
        </div>
        <p>
          {data.hardware?.id || data.name || "本机推理"} · {data.role}{" "}
          {data.hardware?.gpu &&
            " · " + data.hardware.gpu + " / " + data.hardware.layers + " 层"}
        </p>
        <div className="tiles">
          <span>
            本次请求<b>{data.calls || 0} 次</b>
          </span>
          <span>
            令牌用量<b>{data.tokens || 0}</b>
          </span>
          <span>
            累计预估与预留<b>¥{Number(data.cost || 0).toFixed(4)}</b>
          </span>
        </div>
        <label>
          提供商
          <select
            value={draft.provider}
            onChange={(e) => {
              const provider = e.target.value;
              edit({
                provider,
                base: data.bases?.[provider] || "",
                budget: 0,
                rate: 0,
                name: "",
                consent: false,
              });
              key("");
              test({});
            }}
          >
            <option value="local">HuatuoGPT · 本机专业模型</option>
            <option value="openai">OpenAI · 云端辅助</option>
            <option value="deepseek">DeepSeek · 兼容 API</option>
          </select>
        </label>
        {draft.provider !== "local" && (
          <>
            <p>
              仅发送结构化合成事实。密钥只在当前页面会话使用，后端空闲 30
              分钟清除。请先连接获取模型列表，再选择模型并授权。
            </p>
            <label>
              许可地址
              <select value={draft.base} onChange={() => {}} disabled>
                <option>{draft.base}</option>
              </select>
            </label>
            <div className="fields">
              <label>
                API Key
                <input
                  type={show ? "text" : "password"}
                  autoComplete="off"
                  value={secret}
                  placeholder={
                    data.has_key && draft.provider === data.provider
                      ? "已在会话保存"
                      : "输入密钥"
                  }
                  onChange={(e) => key(e.target.value)}
                />
              </label>
              <button onClick={() => toggle(!show)}>
                {show ? "隐藏密钥" : "显示密钥"}
              </button>
            </div>
            <label>
              模型名称
              <select
                value={draft.name}
                onChange={(e) => put({ name: e.target.value })}
              >
                <option value="">连接后选择</option>
                {draft.provider === data.provider &&
                  data.models?.map((m: string) => <option key={m}>{m}</option>)}
              </select>
            </label>
            <div className="fields">
              <label>
                预算上限（元）
                <input
                  type="number"
                  min={0}
                  max={300}
                  value={draft.budget}
                  onChange={(e) => put({ budget: Number(e.target.value) })}
                />
              </label>
              <label>
                输入与输出最高单价（元 / 百万 Token）
                <input
                  type="number"
                  min={0}
                  value={draft.rate}
                  onChange={(e) => put({ rate: Number(e.target.value) })}
                />
              </label>
            </div>
            <p>
              按填写的最高单价估算，失败请求保留预算。不能替代服务商账单或账户限额。
            </p>
            <label className="consent">
              <input
                type="checkbox"
                checked={!!draft.consent}
                onChange={(e) => put({ consent: e.target.checked })}
              />
              仅对合成数据授权按预算调用所选云端服务
            </label>
          </>
        )}
        <div className="buttons">
          <button
            disabled={busy}
            onClick={() =>
              run(async () => {
                test({});
                apply(
                  await api("/model", { ...draft, key: secret || null }, "PUT"),
                );
              })
            }
          >
            应用并测试连接
          </button>
          <button
            disabled={
              busy ||
              !data.ready ||
              draft.provider !== data.provider ||
              draft.name !== data.name ||
              (data.provider !== "local" && !data.consent)
            }
            onClick={() =>
              run(async () => {
                test({});
                test(await api("/model/probe", {}));
                apply(await api("/model"));
              })
            }
          >
            测试实际响应
          </button>
          <button
            disabled={busy}
            onClick={() =>
              run(async () => {
                await api("/model", undefined, "DELETE");
                test({});
                apply(await api("/model"));
              })
            }
          >
            删除密钥并恢复本机
          </button>
        </div>
        {busy && <p role="status">正在请求本机服务，请稍候…</p>}
        {reply.status && (
          <div role="status">
            <p>
              {reply.status} · {reply.model} · {reply.ms} ms ·{" "}
              {reply.tokens || 0} tokens
            </p>
            {reply.proposal && (
              <p>
                识别到 {reply.proposal.symptoms.join("、")} · 引用{" "}
                {reply.proposal.cite} · 候选检测 {reply.proposal.test}
              </p>
            )}
          </div>
        )}
      </section>
      <section className="box">
        <div className="between">
          <h2>
            <Database />
            医学知识库
          </h2>
          <span className="tag">{kb.ready ? "索引可用" : "索引未就绪"}</span>
        </div>
        <p>
          {kb.documents} 个来源 · {kb.chunks - kb.full_text} 条自撰结构化摘要 ·
          原文短引 {kb.full_text} 条
        </p>
        <small>FTS5 · {kb.embedding} · 中文字符向量 · 均未专业审核</small>
        <p>{kb.coverage?.join(" · ")}</p>
        <div className="fields">
          <label>
            检索内容
            <input
              value={term}
              maxLength={100}
              onChange={(e) => query(e.target.value)}
            />
          </label>
          <label>
            月龄
            <input
              type="number"
              value={months}
              min={0}
              max={155}
              onChange={(e) => age(Number(e.target.value))}
            />
          </label>
        </div>
        <button disabled={busy || !term.trim()} onClick={() => run(search)}>
          检索证据
        </button>
        {kb.hits?.map((x: Row) => (
          <details key={x.id}>
            <summary>
              {x.id} · {x.title}
            </summary>
            <p>{x.body}</p>
            <small>
              {x.section} · {x.min_month} 至未满 {x.max_exclusive} 月 ·{" "}
              {x.scene} · {x.region} · {x.version} · {x.license} · {x.review} ·{" "}
              {x.updated} · 得分 {x.score}
            </small>
            <a href={x.url} target="_blank" rel="noreferrer">
              原始来源
            </a>
          </details>
        ))}
        {!kb.hits?.length && <p>未返回适龄证据</p>}
      </section>
      <section className="box">
        <h2>
          <ShieldCheck />
          检测能力与适用限制
        </h2>
        <p>未连接物理设备，未开放真实家庭试剂。</p>
        {Object.values(kb.tests || {}).map((x: any) => (
          <details key={x.test_id}>
            <summary>
              {x.name} · {x.available ? "研究模拟" : "未开放"}
            </summary>
            <p>
              {x.english} · {x.hardware} · {x.sample} · {x.age}
            </p>
            <p>
              {x.indication}。{x.exclude}时不适用。{x.limit}。
            </p>
            <small>
              {x.format} · {x.quality} · {x.repeat} · {x.references.join(" / ")}{" "}
              · {x.review}
            </small>
          </details>
        ))}
      </section>
    </>
  );
}
export function Task({ state, names }: Row) {
  const x = state.tasks?.find((x: Row) => x.test_id === state.plan[0]);
  if (!x) return null;
  return (
    <div className="taskBox">
      <small>
        优先级 {x.priority}　·　{state.retry ? "需重测" : x.status}　·　
        {state.model.accepted?.test === x.test_id
          ? (state.model.accepted.mode || "模型建议") + " · 已核验"
          : "规则校验"}
      </small>
      <h3>{x.name}</h3>
      <p>{x.why}</p>
      <small>
        {x.hardware} · {x.applicability}
      </small>
      <p>接下来会{x.next}</p>
      <details>
        <summary>查看医学依据与其他项目</summary>
        {state.refs
          .filter((r: Row) => x.references.includes(r.id))
          .map((r: Row) => (
            <p key={r.id}>
              <a href={r.url} target="_blank" rel="noreferrer">
                {r.id}
              </a>{" "}
              · {r.body}
            </p>
          ))}
        <p>
          后续候选　
          {state.plan
            .slice(1)
            .map((k: string) => names[k])
            .join("、") || "暂无"}
        </p>
        {Object.entries(state.excluded).map(([k, v]) => (
          <small key={k}>
            {names[k]} · {String(v)}
          </small>
        ))}
      </details>
    </div>
  );
}
export function Analysis({ report, names }: Row) {
  return (
    <>
      <p>
        {report.profile?.nickname} · {report.urgency} · {report.profile?.sex} ·{" "}
        {report.profile?.birth}
      </p>
      {report.reported_temperature != null && (
        <p>自述体温　{report.reported_temperature} °C（未经设备确认）</p>
      )}
      {Object.values(report.reported || {})
        .filter((v: any) => v.type !== "temperature")
        .map((v: any) => (
          <p key={v.type}>
            家长报告 · {names[v.type]} {v.value} {v.unit}（未核实）
          </p>
        ))}
      {report.end_reason && <small>结束原因 · {report.end_reason}</small>}
      {!!report.cancelled?.length && (
        <p>
          已停止后续检测　
          {report.cancelled.map((k: string) => names[k] || k).join("、")}
        </p>
      )}
      {report.model_role?.focus && (
        <small>
          模型整理重点 · {report.model_role.focus}　
          {report.model_role.interpret}
        </small>
      )}
      {report.interpretations?.map((x: Row, i: number) => (
        <p key={i}>
          {names[x.type]}　{x.text}{" "}
          {report.refs.some((r: Row) => r.id === x.ref) && (
            <small>依据 {x.ref}</small>
          )}
        </p>
      ))}
      {report.differential?.length > 0 && (
        <>
          <h3>需由医生鉴别的方向</h3>
          {report.differential.map(([d, r, v]: string[]) => (
            <p key={d}>
              {d} · {v}（{r}）
            </p>
          ))}
        </>
      )}
      <p>{report.followup}</p>
      <details>
        <summary>症状核对与档案信息</summary>
        {Object.entries(report.facts || {}).map(([k, v]) => (
          <p key={k}>
            {k} · {String(v)}
          </p>
        ))}
        <p>用药　{report.medications?.join("、") || "未登记"}</p>
        <p>过敏　{report.allergies?.join("、") || "未登记"}</p>
      </details>
    </>
  );
}
