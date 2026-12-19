import { useState } from "react";
import {
  ArrowRight,
  CalendarCheck2,
  ClipboardList,
  FileUp,
  FolderHeart,
  HeartPulse,
  Plus,
  Trash2,
  Download,
  Check,
  Activity,
} from "lucide-react";
import "./episodes.css";
type Row = Record<string, any>;
const stage: Row = {
  CREATED: "已建立",
  ASSESSING: "主动问询",
  TESTING: "检测中",
  REFERRED: "建议就医",
  AWAITING_HOSPITAL_REPORT: "待补医院报告",
  RECOVERY: "康复观察",
  COMPLETED: "已确认恢复",
  ARCHIVED: "已归档",
};
const track: Row = {
  current: "症状变化",
  mood: "精神状态",
  food: "饮食",
  drink: "饮水",
  urine: "排尿",
  sleep: "睡眠",
  medication: "用药记录",
  revisit: "复诊情况",
  text: "其他反馈",
};
const taskStatus: Row = {
  active: "进行中",
  paused: "已暂停",
  cancelled: "已取消",
  done: "已完成",
  closed: "已归档",
};
const when=(s:string)=>s?new Date(s).toLocaleString("zh-CN",{timeZone:"Asia/Shanghai",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",hour12:false}):"";
const ongoing = (x: Row) =>
  ["ASSESSING", "TESTING", "CREATED"].includes(x.status);
const sorted = (x: Row[]) =>
  [...x].sort((a, b) => b.updated.localeCompare(a.updated));
const vitals: Row = {
  temperature: "体温",
  spo2: "血氧",
  respiratory_rate: "呼吸频率",
  heart_rate: "心率",
  systolic: "收缩压",
  diastolic: "舒张压",
};
export function EpisodeList({ archive, open, compact = false, baseline }: Row) {
  const all = sorted(archive.health_episodes || []);
  const [compare, pick] = useState("");
  const [second, other] = useState("");
  const active = all.filter((e) => e.status !== "ARCHIVED");
  const closed = all.filter((e) => e.status === "ARCHIVED");
  const due = (archive.followup_tasks || []).filter(
    (x: Row) => x.status === "active",
  );
  const rows = compact ? [...active.slice(0, 2), ...closed.slice(0, 1)] : all;
  return (
    <section className="box lifecycle">
      <div className="between">
        <h2>
          <FolderHeart />
          健康事件
        </h2>
        <small>
          {active.length} 件进行中 · {closed.length} 件已归档
        </small>
      </div>
      {!all.length && (
        <p>
          从检测或描述开始，后续问询、医院报告和恢复记录会保存在同一件事里。
        </p>
      )}
      {due.slice(0, compact ? 2 : due.length).map((x: Row) => (
        <button
          className="tasklink"
          key={x.id}
          onClick={() => open(x.episode_id)}
        >
          <CalendarCheck2 />
          {x.due || "康复提醒"}　{x.text}
        </button>
      ))}
      {rows.map((x) => (
        <button className="line" key={x.id} onClick={() => open(x.id)}>
          <span>
            <b>{x.title}</b>
            <small>
              {when(x.created)} ·{" "}
              {x.entry === "device" ? "检测先行" : "描述先行"}
              {x.note ? " · " + x.note : ""}
            </small>
          </span>
          <b className={x.alert ? "warnTag" : "tag"}>
            {x.alert ? "重新就医" : stage[x.status]}
          </b>
          <ArrowRight />
        </button>
      ))}
      {compact && all.length > rows.length && (
        <button className="link" onClick={() => open("")}>
          全部历史事件
        </button>
      )}
      {!compact && all.length > 1 && (
        <details>
          <summary>比较两次健康事件</summary>
          <div className="compare">
            {[
              [compare, pick],
              [second, other],
            ].map(([v, set], i) => {
              const item = all.find((x) => x.id === v);
              return (
                <div key={i}>
                  <select
                    aria-label={"事件" + (i + 1)}
                    value={v as string}
                    onChange={(e) => (set as Function)(e.target.value)}
                  >
                    <option value="">选择事件</option>
                    {all.map((x, j) => (
                      <option
                        value={x.id}
                        key={x.id}
                        disabled={x.id === (i ? compare : second)}
                      >
                        {j + 1} · {x.created.slice(0, 10)} {x.title}
                      </option>
                    ))}
                  </select>
                  {item && (
                    <>
                      <p>
                        {item.duration} · {item.risk || "进行中"}
                      </p>
                      {[
                        ...(archive.vital_measurements || []),
                        ...(archive.ivd_records || []),
                      ]
                        .filter((x) => x.episode_id === v)
                        .map((x) => (
                          <p key={x.id}>
                            {vitals[x.type] || x.type}　{x.value} {x.unit} ·{" "}
                            {x.quality === "valid" ? "有效" : "未采信"}
                          </p>
                        ))}
                      <p>
                        恢复记录　{item.recovered_at?.slice(0, 10) || "待确认"}
                      </p>
                    </>
                  )}
                </div>
              );
            })}
          </div>
        </details>
      )}
      {!compact && (
        <details>
          <summary>医院报告与健康期基线</summary>
          {(archive.hospital_reports || []).map((r: Row) => (
            <button
              className="line"
              key={r.id}
              onClick={() => open(r.episode_id)}
            >
              {r.verified?.hospital || r.hospital || r.format} ·{" "}
              {r.confirmed ? "已核实" : "待核实"} <ArrowRight />
            </button>
          ))}
          <p>仅可纳入家长确认的健康期单项有效读数。发病期间记录不进入基线。</p>
          {(archive.observations || [])
            .filter(
              (r: Row) =>
                vitals[r.type] &&
                r.quality === "valid" &&
                archive.encounters.some(
                  (e: Row) => e.single && e.id === r.encounter_id,
                ),
            )
            .map((r: Row) => (
              <div className="line" key={r.observation_id}>
                <span>
                  {vitals[r.type]} {r.value} {r.unit}
                  <small>
                    {when(r.measured_at)} ·{" "}
                    {r.source === "simulated" ? "模拟" : "录入"}
                  </small>
                </span>
                {r.healthy_confirmed ? (
                  "已确认"
                ) : (
                  <button onClick={() => baseline(r.observation_id)}>
                    确认健康期
                  </button>
                )}
              </div>
            ))}
        </details>
      )}
    </section>
  );
}
const labKeys = {
  name: "项目",
  value: "数值",
  unit: "单位",
  reference: "参考范围",
};
function Hospital({ r, verify, download, busy, canEdit }: Row) {
  const [labs, setLabs] = useState<Row[]>(r.rows);
  return (
    <details className="medical" open={!r.confirmed} key={r.id}>
      <summary>
        {r.verified?.hospital || r.hospital || "医院报告"} ·{" "}
        {r.confirmed ? "已核实" : "待核实"}
      </summary>
      <button className="link" onClick={() => download(r)}>
        <Download />
        下载原件
      </button>
      {r.confirmed ? (
        <>
          <p>
            {r.verified.date} · 家长核实的医嘱　{r.verified.advice}
          </p>
          {r.verified.rows.map((x: Row, i: number) => (
            <div className="line" key={i}>
              <b>{x.name}</b>
              {x.value} {x.unit}
              <small>参考范围 {x.reference || "未提供"}</small>
            </div>
          ))}
        </>
      ) : canEdit ? (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const fd = new FormData(e.currentTarget);
            verify(r.id, {
              ...Object.fromEntries(fd),
              rows: labs,
              confirm: true,
            });
          }}
        >
          <p>
            {r.method} · {r.notice}
          </p>
          <details>
            <summary>对照识别原文</summary>
            <pre>{r.excerpt || "未识别到可用文字"}</pre>
          </details>
          <div className="fields">
            <label>
              医院名称
              <input
                name="hospital"
                defaultValue={r.hospital}
                required
                maxLength={100}
              />
            </label>
            <label>
              检查日期
              <input type="date" name="date" defaultValue={r.date} required />
            </label>
          </div>
          {labs.map((row, i) => (
            <div className="labline" key={i}>
              {Object.entries(labKeys).map(([k, label]) => (
                <label key={k}>
                  {label}
                  <input
                    value={row[k] || ""}
                    maxLength={50}
                    required={k === "value" || k === "name"}
                    onChange={(e) =>
                      setLabs(
                        labs.map((x, j) =>
                          i === j ? { ...x, [k]: e.target.value } : x,
                        ),
                      )
                    }
                  />
                </label>
              ))}
              <button
                type="button"
                aria-label="移除项目"
                onClick={() => setLabs(labs.filter((_, j) => i !== j))}
              >
                <Trash2 />
              </button>
            </div>
          ))}
          <button type="button" onClick={() => setLabs([...labs, {}])}>
            <Plus />
            补充检验项
          </button>
          <label>
            医生建议（按原件核对）
            <textarea name="advice" maxLength={300} required />
          </label>
          <label>
            孩子现在的情况
            <input name="current" maxLength={300} />
          </label>
          <label className="consent">
            <input type="checkbox" required />
            已逐项核对合成报告，确认以上内容
          </label>
          <button className="primary" disabled={busy}>
            确认并重新评估
          </button>
        </form>
      ) : (
        <small>未确认，未纳入记录</small>
      )}
    </details>
  );
}
export function Episode({
  data,
  api,
  run,
  reload,
  back,
  resume,
  download,
  remove,
  save,
  busy,
}: Row) {
  const ep = data.episode;
  const path = "/episodes/" + ep.id;
  const submit = (url: string, body: any) =>
    run(async () => {
      await reload(await api(path + url, body));
      window.scrollTo(0, 0);
    });
  const act = (op: string, fields: Row = {}) =>
    submit("/actions", { op, ...fields });
  const status = ep.status,
    archived = status === "ARCHIVED",
    recovery = status === "RECOVERY";
  const idx = ongoing(ep)
    ? 0
    : status === "REFERRED"
      ? 1
      : status === "AWAITING_HOSPITAL_REPORT"
        ? 2
        : recovery
          ? 3
          : 4;
  const records = data.recovery_records || [];
  const [edit, setEdit] = useState<Row>({});
  const [file, choose] = useState<File>();
  const submitForm = (op: string) => (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    act(op, Object.fromEntries(new FormData(e.currentTarget)));
  };
  const tasks = data.followup_tasks || [];
  return (
    <div className="episode lifecycle">
      <div className="between">
        <button onClick={back}>回到首页</button>
        <div className="buttons">
          <button onClick={() => window.print()}>打印</button>
          <button onClick={() => save(data)}>
            <Download />
            导出事件
          </button>
        </div>
      </div>
      <section className="box ephead">
        <small>
          {data.profile.nickname}　·　{when(ep.created)} 建立　·　
          {ep.entry === "device" ? "检测先行" : "描述先行"}
        </small>
        <div className="between">
          <h1>{ep.title}</h1>
          <b className="tag">{stage[status]}</b>
        </div>
        <div className="steps">
          {["预检", "就医", "报告", "康复", "归档"].map((v, i) => (
            <span key={v} className={i === idx ? "here" : ""}>
              {i + 1}　{v}
            </span>
          ))}
        </div>
        {ep.alert && (
          <p className="alert" role="alert">
            {ep.alert}
          </p>
        )}
        {ep.latest && !archived && status!=="COMPLETED" && status!=="AWAITING_HOSPITAL_REPORT" && !ep.alert && <p>{ep.latest.reason}</p>}
        {recovery&&ep.review_model&&<small>随访模型 · {ep.review_model.status}　{ep.review_model.selected?"建议重点 · "+ep.review_model.selected:"沿用安全规则"}</small>}
        {ongoing(ep) && (
          <button className="primary" onClick={() => resume(ep.id)}>
            继续本次预检 <ArrowRight />
          </button>
        )}
        {status === "REFERRED" && (
          <>
            <p>仅在已完成就医后继续。遇到紧急情况请立即求助，勿等待上传。</p>
            <button
              className="primary"
              disabled={busy}
              onClick={() => act("visited", { confirm: true })}
            >
              我已就医，补充报告
            </button>
          </>
        )}
        {status === "COMPLETED" && (
          <button
            className="primary"
            disabled={busy}
            onClick={() => act("archive")}
          >
            归档并更新健康档案
          </button>
        )}
        {archived && (
          <p>
            家长已确认恢复 · {when(ep.recovered_at)}
            　已写入个人档案，未自动更新健康基线。
          </p>
        )}
      </section>
      {(status === "AWAITING_HOSPITAL_REPORT" ||
        recovery ||
        data.hospital_reports.length > 0) && (
        <section className="box">
          <h2>
            <FileUp />
            医院报告
          </h2>
          {["AWAITING_HOSPITAL_REPORT", "RECOVERY"].includes(status) && (
            <>
              <p>仅上传合成文件，PDF、JPG、PNG，最大 2 MB。原件保存在本机。</p>
              <div className="buttons">
                <input
                  aria-label="选择医院报告"
                  type="file"
                  accept=".pdf,.jpg,.jpeg,.png"
                  onChange={(e) => choose(e.target.files?.[0])}
                />
                <button
                  disabled={!file || busy}
                  onClick={() =>
                    run(async () => {
                      await api(path + "/hospital", file);
                      choose(undefined);
                      await reload(await api(path));
                    })
                  }
                >
                  {busy ? "正在处理…" : "读取报告"}
                </button>
              </div>
            </>
          )}
          {data.hospital_reports.map((r: Row) => (
            <Hospital
              key={r.id}
              r={r}
              verify={(rid: string, v: Row) =>
                submit("/hospital/" + rid + "/confirm", v)
              }
              download={(x: Row) =>
                download(path + "/hospital/" + x.id, x.format)
              }
              busy={busy}
              canEdit={recovery || status === "AWAITING_HOSPITAL_REPORT"}
            />
          ))}
          {status === "AWAITING_HOSPITAL_REPORT" && (
            <details>
              <summary>没有纸质报告，记录就医反馈</summary>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  act("recover", {
                    ...Object.fromEntries(new FormData(e.currentTarget)),
                    confirm: true,
                  });
                }}
              >
                <label>
                  已核实的医生建议
                  <input name="text" required maxLength={300} />
                </label>
                <label>
                  目前情况
                  <input name="current" maxLength={300} />
                </label>
                <button disabled={busy}>确认并进入观察</button>
              </form>
            </details>
          )}
        </section>
      )}
      {recovery && (
        <section className="box">
          <h2>
            <HeartPulse />
            康复观察
          </h2>
          <p>
            {ep.followup ||
              "按就医反馈记录孩子的变化。出现危险信号请立即求助。"}
          </p>
          <form key={records.length} onSubmit={submitForm("track")}>
            <div className="fields">
              {Object.entries(track).map(([k, name]) => (
                <label key={k}>
                  {String(name)}
                  <input
                    name={k}
                    maxLength={160}
                    placeholder={
                      k === "current"
                        ? "可写症状、体温及其他读数"
                        : "按实际情况填写"
                    }
                  />
                </label>
              ))}
            </div>
            <div className="buttons">
              <button className="primary" disabled={busy}>
                记录并评估变化
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => act("visited", { confirm: true })}
              >
                已再次就医
              </button>
            </div>
          </form>
        </section>
      )}
      {(recovery || tasks.length > 0) && (
        <section className="box">
          <h2>
            <CalendarCheck2 />
            追踪任务
          </h2>
          <small>只在网页内展示，不发送外部通知。</small>
          {tasks.map((x: Row) => (
            <div key={x.id} className="line">
              <span>
                {x.text}
                <small>
                  {x.source} · {x.due || "未设日期"} · {taskStatus[x.status]}
                </small>
              </span>
              {recovery && ["active", "paused"].includes(x.status) && (
                <div className="buttons">
                  <button onClick={() => setEdit(x)}>编辑</button>
                  {[
                    x.status === "active" ? "paused" : "active",
                    "done",
                    "cancelled",
                  ].map((k) => (
                    <button
                      key={k}
                      disabled={busy}
                      onClick={() =>
                        act("task", {
                          task_id: x.id,
                          task_status: k,
                          due: x.due,
                        })
                      }
                    >
                      {
                        (
                          {
                            active: "恢复",
                            paused: "暂停",
                            done: "完成",
                            cancelled: "取消",
                          } as Row
                        )[k]
                      }
                    </button>
                  ))}
                </div>
              )}
            </div>
          ))}
          {recovery && (
            <form
              key={(edit.id || "new") + ep.sequence}
              onSubmit={(e) => {
                e.preventDefault();
                act("task", {
                  task_id: edit.id || "",
                  ...Object.fromEntries(new FormData(e.currentTarget)),
                });
                setEdit({});
              }}
            >
              <div className="fields">
                <label>
                  观察事项
                  <input
                    name="text"
                    maxLength={200}
                    required
                    defaultValue={edit.text}
                  />
                </label>
                <label>
                  计划日期
                  <input type="date" name="due" defaultValue={edit.due} />
                </label>
              </div>
              <button disabled={busy}>
                {edit.id ? "保存任务" : "添加任务"}
              </button>
            </form>
          )}
        </section>
      )}
      {recovery && records.some((r:Row)=>r.at>(ep.tracking_start||"")) && (
        <section className="box">
          <h2>结束观察</h2>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              act("complete", { confirm: true });
            }}
          >
            <label className="consent">
              <input required type="checkbox" />
              由我确认孩子已经恢复，结束本次观察
            </label>
            <button disabled={busy}>
              <Check />
              确认恢复
            </button>
          </form>
        </section>
      )}
      <section className="box">
        <h2>
          <ClipboardList />
          {archived ? "完整健康事件报告" : "就医前摘要"}
        </h2>
        <p>
          起病　{ep.duration || "待核实"}　·　{ep.title}
        </p>
        {ep.referral && (
          <>
            <b>
              {ep.referral.risk} · {ep.referral.department} ·{" "}
              {ep.referral.urgency}
            </b>
            <p>{ep.referral.next}</p>
            <p>
              与医生核对　
              {ep.referral.unknown.join("、") || "症状、读数、接触史和既往用药"}
            </p>
          </>
        )}
        {Object.entries(ep.reported || {}).map(([k, v]: [string, any]) => (
          <p key={k}>
            家长报告 {vitals[k]} {v.value} {v.unit} · 待核实
          </p>
        ))}
        <h3>问询与症状</h3>
        {data.consultation_records.map((x: Row) => (
          <div className="line" key={x.id}>
            <span>
              {x.turn.question}
              <small>{when(x.at)}</small>
            </span>
            <b>{x.turn.answer}</b>
          </div>
        ))}
        <h3>
          <Activity /> 测量与抗原
        </h3>
        {[...data.vital_measurements, ...data.ivd_records].map((x: Row) => (
          <div className="line" key={x.id}>
            <span>
              {vitals[x.type] || x.type}　{x.value} {x.unit}
              <small>
                {when(x.measured_at)} · {x.device_id} ·{" "}
                {x.source === "simulated"
                  ? "模拟"
                  : x.source === "manual"
                    ? "手动"
                    : "设备"}
              </small>
            </span>
            {x.quality === "valid" ? "已记录" : "无效或未核实"}
          </div>
        ))}
        {data.clinical_records.map((x: Row) => (
          <p key={x.id}>
            {x.source}　{x.advice}
          </p>
        ))}
        {records.length > 0 && (
          <>
            <h3>康复过程</h3>
            {Object.entries(vitals).map(([k,name])=>{
              const points=records.flatMap((r:Row)=>(r.readings||[]).filter((x:Row)=>x.type===k&&x.status==="确认"&&!x.historical));
              return points.length?<p key={k}>{String(name)} · 家长报告（未核实）　{points.map((x:Row)=>x.value+" "+x.unit).join(" → ")}</p>:null
            })}
            {records.map((x: Row) => (
              <div className="line" key={x.id}>
                <b>{when(x.at)}</b>
                <span>
                  {Object.keys(track)
                    .filter((k) => x[k])
                    .map((k) => track[k] + "　" + x[k])
                    .join(" · ")}
                </span>
              </div>
            ))}
          </>
        )}
        <details>
          <summary>医学证据 · {data.medical_evidence.length} 条</summary>
          {data.medical_evidence.map((r: Row) => (
            <p key={r.id}>
              <a href={r.url} rel="noreferrer" target="_blank">
                {r.title} · {r.section}
              </a>
              　{r.body}
            </p>
          ))}
        </details>
        <details>
          <summary>查看事件与行动记录</summary>
          {data.audit_logs.map((a: Row) => (
            <div key={a.id} className="line">
              <span>
                {a.kind} · {stage[a.after]}
                <small>
                  {when(a.at)}　{a.review}　{a.model?.status} {a.model?.action}
                </small>
                {a.action?.reason}
              </span>
            </div>
          ))}
        </details>
        <small>合成病例 · 课程研究原型 · 未经临床验证</small>
      </section>
      <details className="box">
        <summary>事件备注与管理</summary>
        <form onSubmit={submitForm("note")}>
          <label>
            补充说明
            <input name="text" defaultValue={ep.note} maxLength={300} />
          </label>
          <button>保存备注</button>
        </form>
        <button className="emergency" onClick={() => remove(path)}>
          删除事件及关联记录
        </button>
      </details>
    </div>
  );
}
