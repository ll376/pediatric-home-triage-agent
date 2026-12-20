import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  ArrowRight,
  ChevronRight,
  ChevronDown,
  ClipboardList,
  FileText,
  HeartPulse,
  Home,
  Plus,
  Settings,
  ShieldCheck,
  Sprout as Logo,
  Stethoscope,
  Thermometer,
  UserRound,
  UsersRound,
  Wind,
  Send,
  Volume2,
  Trash2,
  Download,
  Printer,
  MonitorSmartphone,
  TriangleAlert,
  Heart,
  Clock3,
  NotebookPen,
} from "lucide-react";
import { Episode, EpisodeList } from "./Episodes";
import Sprout from "./Sprout";
import "./style.css";
import { Console, Task, Analysis } from "./Review";
const modelSession = crypto.randomUUID();

type Row = Record<string, any>;
const units: Record<string, string> = {
  temperature: "°C",
  spo2: "%",
  heart_rate: "bpm",
  respiratory_rate: "次/分钟",
  systolic: "mmHg",
  diastolic: "mmHg",
};
const names: Record<string, string> = {
  temperature: "体温",
  spo2: "血氧",
  heart_rate: "心率",
  respiratory_rate: "呼吸频率",
  systolic: "收缩压",
  diastolic: "舒张压",
  新冠: "新冠",
  甲流: "甲流",
  乙流: "乙流",
  RSV: "RSV",
};
const defaults: Row = {
  temperature: 38.1,
  spo2: 98,
  heart_rate: 95,
  respiratory_rate: 24,
  systolic: 100,
  diastolic: 64,
};
const kinds: Row = {
  conditions: "病史、慢病与康复",
  allergies: "过敏",
  vaccinations: "疫苗",
  medications: "用药",
  attachments: "已确认文件摘要",
  reminders: "复测提醒",
};
const quality: Row = {
  valid: "质量标记有效",
  invalid: "无效",
  unknown: "质量未知",
};
const source: Row = {
  simulated: "模拟设备",
  manual: "手动录入",
  device: "外接设备",
};
const nav = [
  ["首页", Home],
  ["健康档案", UsersRound],
  ["预检报告", ClipboardList],
  ["模拟面板", MonitorSmartphone],
  ["设置", Settings],
] as const;
const blank = { nickname: "", birth: "", sex: "未填", height: "", weight: "" };
function dt(d = new Date()) {
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 16);
}
function save(data: Row) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
  );
  a.download = "小芽-合成记录.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 500);
}
function age(b: string) {
  const d = new Date(),
    a = new Date(b + "T00:00:00"),
    m =
      (d.getFullYear() - a.getFullYear()) * 12 +
      d.getMonth() -
      a.getMonth() -
      Number(d.getDate() < a.getDate());
  return m < 1
    ? Math.floor((+d - +a) / 86400000) + " 天"
    : m < 24
      ? m + " 个月"
      : Math.floor(m / 12) + " 岁 " + (m % 12) + " 个月";
}
function Readings({ items }: { items: Row[] }) {
  return (
    <>
      {items.map((x: Row) => (
        <div className="line" key={x.observation_id}>
          <span>
            {names[x.type]}　
            <b>
              {x.value} {x.unit}
            </b>
            <small>
              {source[x.source]} · {x.method} · {quality[x.quality]}
            </small>
          </span>
          <small>{new Date(x.measured_at).toLocaleString("zh-CN",{timeZone:"Asia/Shanghai"})}</small>
        </div>
      ))}
    </>
  );
}
function Inspector({child,episode,rev}:{child:string;episode:string;rev:number}){
 const [data,update]=useState("");
 const token=React.useRef<HTMLInputElement>(null);
 useEffect(()=>update(""),[rev]);
 return <details className="box"><summary>研发核对 · 本机授权</summary>
 <input ref={token} type="password" placeholder="本机研发口令" autoComplete="off"/>
 <button onClick={async()=>{const r=await fetch("/api/v1/dev/"+episode,{headers:{"X-Child-ID":child,"X-Dev-Token":token.current?.value||""},cache:"no-store"}); update(r.ok?JSON.stringify(await r.json(),null,2):"未启用或无权限")}}>查看当前决策</button>
 <pre style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere"}}>{data}</pre></details>
}
function App() {
  const latest = React.useRef<Record<string, number>>({});
  const [page, go] = useState("首页"),
    [children, list] = useState<Row[]>([]),
    [who, select] = useState<Row>({}),
    [archive, history] = useState<Row>({}),
    [state, set] = useState<Row>({}),
    [report, show] = useState<Row>({}),
    [modal, open] = useState(""),
    [form, edit] = useState<Row>(blank),
    [error, warn] = useState(""),
    [busy, wait] = useState(false),
    [msg, say] = useState(""),
    [type, choose] = useState("temperature"),
    [val, value] = useState("38.1"),
    [src, mode] = useState("simulated"),
    [q, check] = useState("valid"),
    [device, connect] = useState("sim-01"),
    [devices, hardware] = useState<Row[]>([]),
    [kind, group] = useState("conditions"),
    [entry, write] = useState<Row>({}),
    [parsed, file] = useState<Row>({}),
    [bulletin, news] = useState<Row>({}),
    [now, tick] = useState(Date.now()),
    [sound, voice] = useState(false),
    [trend, graph] = useState("temperature");
  const [detail, setDetail] = useState<Row>({});
  const guest = !!who.token;
  const active = state.id && state.step !== "report";
  const readings: Row[] = archive.observations || [];
  const auth = (p: Row) => ({
    "X-Model-Session": modelSession,
    "X-Child-ID": p.id || "",
    "X-Guest-Token": p.token || "",
  });
  async function api(
    path: string,
    body?: any,
    method = body === undefined ? "GET" : "POST",
    p = who,
  ) {
    const r = await fetch("/api/v1" + path, {
      method,
      headers: {
        ...auth(p),
        "Content-Type":
          body instanceof File
            ? "application/octet-stream"
            : "application/json",
      },
      cache: "no-store",
      body: body instanceof File ? body : JSON.stringify(body),
    });
    if (!r.ok) throw Error((await r.json()).detail || "请求失败");
    return r.json();
  }
  async function run(fn: () => Promise<any>) {
    if (busy) return;
    wait(true);
    warn("");
    try {
      await fn();
    } catch (e) {
      warn(
        e instanceof TypeError
          ? "未连接本机服务，请检查启动窗口。"
          : String(e).replace("Error: ", ""),
      );
    } finally {
      wait(false);
    }
  }
  function reset() {
    set({});
    show({});
    setDetail({});
    history({});
    file({});
    write({});
    say("");
    open("");
    go("首页");
    choose("temperature");
    value(String(defaults.temperature));
    mode("simulated");
    check("valid");
    connect("sim-01");
    edit(blank);
    window.speechSynthesis?.cancel();
  }
  async function switchTo(p: Row) {
    if (guest) await api("/guests", undefined, "DELETE").catch(() => {});
    reset();
    select(p);
    if (p.id && !p.token)
      history(await api("/children/" + p.id, undefined, "GET", p));
  }
  async function load(id?: string) {
    const c = await api("/children");
    list(c);
    await switchTo(c.find((x: Row) => x.id === id) || c[0] || {});
  }
  async function refresh() {
    if (!guest && who.id) history(await api("/children/" + who.id));
  }
  useEffect(() => {
    run(async () => {
      hardware(await api("/devices"));
      await load();
      news(await api("/public-health"));
    });
    const timer = setInterval(() => tick(Date.now()), 15000);
    return () => clearInterval(timer);
  }, []);
  useEffect(() => {
    if (!guest) return;
    function leave() {
      fetch("/api/v1/guests", {
        method: "DELETE",
        headers: auth(who),
        keepalive: true,
      }).catch(() => {});
      reset();
      select({});
    }
    window.addEventListener("pagehide", leave);
    return () => window.removeEventListener("pagehide", leave);
  }, [who]);
  useEffect(() => {
    const forget = () => {
      fetch("/api/v1/model", {
        headers: { "X-Model-Session": modelSession },
        method: "DELETE",
        keepalive: true,
      }).catch(() => {});
    };
    window.addEventListener("pagehide", forget);
    return () => window.removeEventListener("pagehide", forget);
  }, []);
  useEffect(() => {
    window.scrollTo(0, 0);
    warn("");
  }, [page]);
  function changeType(t: string) {
    choose(t);
    value(units[t] && src === "manual" ? "" : String(defaults[t] ?? "未测"));
    if (!units[t]) mode("manual");
  }
  function speak(text: string) {
    if ("speechSynthesis" in window) {
      speechSynthesis.cancel();
      const local = speechSynthesis
        .getVoices()
        .find((v) => v.localService && v.lang.startsWith("zh"));
      if (!local) {
        warn("未找到本机中文语音，请使用文字。");
        voice(false);
        return;
      }
      const u = new SpeechSynthesisUtterance(text);
      u.voice = local;
      u.lang = "zh-CN";
      speechSynthesis.speak(u);
    }
  }
  function profile(action: string) {
    edit(
      action === "编辑档案"
        ? who
        : { ...blank, nickname: action === "访客模式" ? "访客" : "" },
    );
    open(action);
  }
  async function accept(s: Row, panel = false) {
    if ((latest.current[s.id] || 0) > s.revision) return;
    latest.current[s.id] = s.revision;
    set(s);
    if (!guest && !s.report && !s.single) {
      const episodes = await api("/episodes");
      history((old: Row) => ({
          ...old,
          health_episodes: episodes,
          observations: [...(old.observations || []).filter((x: Row) =>
            !s.measurements.some((m: Row) => m.observation_id === x.observation_id)
          ), ...s.measurements],
        }));
    }
    say("");
    check("valid");
    if (s.report) {
      show({ ...s.report, id: s.id });
      go("报告详情");
      await refresh();
    } else {
      if (s.step === "measure") {
        const next = s.plan.find(
          (v: string) =>
            !s.measurements.some(
              (x: Row) => x.type === v && x.quality === "valid",
            ),
        );
        if (next && s.request) {
          changeType(next);
          mode("simulated");
          connect(s.request.device_id);
          value(String(defaults[next] ?? "未测"));
        }
      }
      go(panel ? "模拟面板" : "预检中");
    }
    if (sound && !guest) speak(s.prompt || s.report?.next || "等待检测");
  }
  async function reload(data: Row) {
    setDetail(data);
    await refresh();
  }
  const openEvent = (id: string) =>
    run(async () => {
      if (!id) {
        go("健康档案");
        return;
      }
      await reload(await api("/episodes/" + id));
      go("健康事件");
    });
  const resume = (id: string) =>
    run(async () => {
      await accept(await api("/encounters/" + id));
    });
  const baseline = (id: string) =>
    run(async () => {
      if (confirm("确认是健康期的独立测量，不属于发病或康复期？")) {
        await api("/baseline/" + id, { confirm: true });
        await refresh();
      }
    });
  async function downloadOriginal(path: string, format: string) {
    await run(async () => {
      const r = await fetch("/api/v1" + path, { headers: auth(who) });
      if (!r.ok) throw Error("不能读取该报告");
      const a = document.createElement("a");
      a.href = URL.createObjectURL(await r.blob());
      a.download = "合成报告." + format.toLowerCase();
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    });
  }
  function remove(path: string) {
    run(async () => {
      if (!confirm("永久删除本事件的就诊、原始文件、检测与随访记录？")) return;
      await api(path, { confirm: true }, "DELETE");
      set({});
      setDetail({});
      show({});
      await refresh();
      go("首页");
    });
  }
  async function switchEntry(device: boolean, id = state.id) {
    if (device) {
      choose("temperature");
      value("36.6");
      connect("sim-01");
      mode("simulated");
    }
    await accept(
      await api("/encounters/" + id + "/entry", {
        mode: device ? "device" : "description",
      }),
    );
  }
  async function begin(
    single = false,
    panel = false,
    device = false,
    fresh = false,
  ) {
    if (!who.id) {
      profile("新建档案");
      return;
    }
    if (!single && !fresh) {
      const prior =
        active && !state.single
          ? state.id
          : (archive.health_episodes || [])
              .slice()
              .reverse()
              .find((x: Row) => ["ASSESSING", "TESTING"].includes(x.status))
              ?.id;
      if (prior) {
        const saved = await api("/encounters/" + prior);
        if (device && !saved.free_measure && !saved.pair_pending)
          return switchEntry(true, prior);
        if (!device && saved.free_measure) return switchEntry(false, prior);
        return accept(saved);
      }
    }
    if (active && !fresh && single) {
      go(state.step === "measure" && panel ? "模拟面板" : "预检中");
      return;
    }
    mode("simulated");
    choose("temperature");
    value(String(defaults.temperature));
    connect("sim-01");
    if (device) value("36.6");
    await accept(
      await api("/encounters", {
        single,
        entry: device ? "device" : "description",
      }),
      panel,
    );
  }
  async function tryCase(m:number,text:string,unavailable:string[]){
    const current=new Date();
    const day=Math.min(current.getDate(),new Date(current.getFullYear(),current.getMonth()-m+1,0).getDate())
    const birth=dt(new Date(current.getFullYear(),current.getMonth()-m,day,12)).slice(0,10);
    const child=await api("/children",{birth,nickname:"体验"+(m<12?m+"月":Math.floor(m/12)+"岁"),synthetic:true});
    await load(child.id);
    const session=await api("/encounters",{unavailable},"POST",child);
    const result=await api("/encounters/"+session.id+"/messages",{text},"POST",child);
    set(result);say("");
    if(result.report){show({...result.report,id:session.id});go("报告详情");}
    else {if(result.plan?.length)changeType(result.plan[0]);go("预检中")}
    history(await api("/children/"+child.id,undefined,"GET",child));
  }
  const send = (text: string) =>
    run(async () =>
      accept(await api("/encounters/" + state.id + "/messages", { text })),
    );
  const reports: Row[] = [...(archive.reports || [])].reverse();
  const due = (archive.reminders || []).filter(
    (r: Row) => Date.parse(r.at) <= now,
  );
  const title =
    page === "预检中" ? (state.single ? "单项检测" : "症状预检") : page;
  const chart = readings
    .filter((r) => r.type === trend && r.quality === "valid")
    .sort((a, b) => Date.parse(a.measured_at) - Date.parse(b.measured_at))
    .slice(-12);
  const ys = chart.map((x) => x.value),
    lo = Math.min(...ys),
    hi = Math.max(...ys);
  const points = chart.map((x, i) => [
    20 + (i * 480) / Math.max(chart.length - 1, 1),
    95 - ((x.value - lo) * 66) / (hi - lo || 1),
  ]);
  const selectable = state.single || state.free_measure;
  const meter = (
    <section className="box">
      <div className="between">
        <h2>
          <Activity /> {selectable ? "选择检测项目" : "检测计划"}
        </h2>
        <span className="tag">
          {src === "simulated" ? "模拟数据" : "手动记录"}
        </span>
      </div>
      {!state.free_measure && <Task state={state} names={names} />}
      {state.retry && (
        <p className="alert">上次信号无效或未知，仅可再测一次。</p>
      )}
      <Readings items={state.measurements || []} />
      {(selectable || state.pair_pending) &&
        src === "simulated" &&
        (type === "systolic" || state.request?.test_id === "diastolic") && (
          <p>
            专业场景模拟 ·{" "}
            {type === "systolic"
              ? "提交收缩压后，将接续舒张压记录。"
              : "请提交同一模拟设备的舒张压。"}
            不能据此判断血压正常。
          </p>
        )}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          const fd = new FormData(e.currentTarget);
          run(async () =>
            accept(
              await api("/observations", {
                observation_id: crypto.randomUUID(),
                child_id: who.id,
                encounter_id: state.id,
                device_id:
                  src === "manual"
                    ? "manual"
                    : device === "offline"
                      ? "sim-01"
                      : device,
                type,
                value: units[type] ? Number(val) : val,
                unit: units[type] || "定性",
                measured_at: new Date().toISOString(),
                source: src,
                quality: q,
                method: src === "manual" ? "手动转录" : "软件模拟",
                metadata: units[type]
                  ? {
                      ...((selectable || state.pair_pending) &&
                      src === "simulated" &&
                      ["systolic", "diastolic"].includes(type) &&
                      (type === "systolic" || state.request)
                        ? { pair: "yes" }
                        : {}),
                      connection:
                        device === "offline" && src !== "manual"
                          ? "offline"
                          : "online",
                    }
                  : Object.fromEntries(fd),
              }),
              page === "模拟面板",
            ),
          );
        }}
      >
        <div className="fields">
          <label>
            检测项目
            <select
              disabled={!selectable || !!state.request}
              value={type}
              onChange={(e) => changeType(e.target.value)}
            >
              {Object.keys(names).map((k) => (
                <option value={k} key={k}>
                  {names[k]}
                </option>
              ))}
            </select>
          </label>
          <label>
            来源
            <select
              disabled={!!state.request && (state.single || state.pair_pending)}
              value={src}
              onChange={(e) => {
                mode(e.target.value);
                value(
                  e.target.value === "manual" ? "" : String(defaults[type]),
                );
              }}
            >
              {(units[type] || !selectable) && (
                <option value="simulated">模拟设备</option>
              )}
              <option value="manual">手动录入</option>
            </select>
          </label>
          {src === "simulated" && (
            <label>
              模拟设备
              <select value={device} onChange={(e) => connect(e.target.value)}>
                {devices
                  .filter(
                    (x) =>
                      x.connected &&
                      x.source === "simulated" &&
                      x.types.includes(type),
                  )
                  .map((x) => (
                    <option key={x.id} value={x.id}>
                      {x.name}
                    </option>
                  ))}
                <option value="offline">模拟断线</option>
              </select>
            </label>
          )}
          <label>
            结果 {units[type]}
            {units[type] ? (
              <input
                required
                type="number"
                step="any"
                min="0"
                value={val}
                onChange={(e) => value(e.target.value)}
              />
            ) : (
              <select
                aria-label="结果"
                value={val}
                onChange={(e) => value(e.target.value)}
              >
                {["未测", "阳性", "阴性", "无效"].map((x) => (
                  <option key={x}>{x}</option>
                ))}
              </select>
            )}
          </label>
          <label>
            信号质量
            <select value={q} onChange={(e) => check(e.target.value)}>
              {Object.keys(quality).map((k) => (
                <option value={k} key={k}>
                  {quality[k]}
                </option>
              ))}
            </select>
          </label>
          {!units[type] &&
            Object.entries({
              kit: "试剂名称",
              sample: "样本类型",
              age: "适用年龄",
              ifu: "说明书来源",
            }).map(([k, n]) => (
              <label key={k}>
                {n}
                <input
                  key={type + k}
                  name={k}
                  readOnly={!!state.request && src !== "manual"}
                  defaultValue={state.request?.metadata?.[k] || ""}
                  required
                />
              </label>
            ))}
        </div>
        <p>
          {units[type]
            ? "选择来源并核对数值、单位和质量后提交。质量标记不代表设备准确。"
            : "仅研究模拟或转录合成结果。未核实居家适用性，不推荐试剂。阴性不能排除感染。"}
        </p>
        <div className="buttons">
          <button className="primary" disabled={busy}>
            {src === "simulated" ? "提交模拟数据" : "确认录入"}
          </button>
          {!selectable && !state.pair_pending && (
            <button type="button" disabled={busy} onClick={() => send("跳过")}>
              暂缺此项，继续评估
            </button>
          )}
          <button
            hidden={!state.single && !state.answers?.danger && !(state.policy==="3.1"&&state.turns.length)}
            disabled={busy}
            type="button"
            onClick={() =>
              run(async () =>
                accept(await api("/encounters/" + state.id + "/finish", {})),
              )
            }
          >
            跳过并生成报告
          </button>
        </div>
      </form>
    </section>
  );
  const danger = (
    <aside className="alert">
      <TriangleAlert size={19} />
      呼吸困难、口唇发紫、抽搐、叫不醒或无法喝水时，立即拨打 120
      或就近急诊，不要等待检测。
    </aside>
  );
  const input = (
    <form
      className="composer"
      onSubmit={(e) => {
        e.preventDefault();
        if (msg.trim()) send(msg);
      }}
    >
      <input
        aria-label="描述症状"
        maxLength={300}
        value={msg}
        onChange={(e) => say(e.target.value)}
        placeholder="输入合成症状或补充变化…"
      />
      <button
        aria-label="发送"
        className="primary"
        disabled={busy || !msg.trim()}
      >
        <Send />
      </button>
    </form>
  );
  const manage = (
    <section className="box">
      <h2>
        <NotebookPen />
        健康记录
      </h2>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          run(async () => {
            await api(
              "/records/" + kind + (entry.id ? "/" + entry.id : ""),
              {
                text: entry.text,
                at: new Date(entry.at || Date.now()).toISOString(),
              },
              entry.id ? "PUT" : "POST",
            );
            write({});
            file({});
            await refresh();
          });
        }}
      >
        <div className="fields">
          <label>
            类别
            <select
              value={kind}
              onChange={(e) => {
                group(e.target.value);
                write({});
                file({});
              }}
            >
              {Object.keys(kinds).map((k) => (
                <option key={k} value={k}>
                  {kinds[k]}
                </option>
              ))}
            </select>
          </label>
          <label>
            日期和时间
            <input
              required
              type="datetime-local"
              value={entry.at || dt()}
              onChange={(e) => write({ ...entry, at: e.target.value })}
            />
          </label>
        </div>
        {kind === "attachments" && (
          <>
            <p>
              本机临时解析 PDF 文本、PNG 或 JPEG 尺寸，最多 2
              MB。图片请手动转录。只保存确认后的摘要。
            </p>
            <input
              type="file"
              accept=".pdf,.png,.jpg,.jpeg"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f)
                  run(async () => {
                    file({});
                    const res = await api("/parse", f);
                    file(res);
                    write({ text: res.values.join("，") });
                  });
              }}
            />
            <p>
              {parsed.format} {parsed.size?.join(" × ")}{" "}
              {parsed.format && !parsed.values.length ? "未识别到数值" : ""}
            </p>
          </>
        )}
        <label>
          合成记录
          <input
            required
            maxLength={200}
            value={entry.text || ""}
            placeholder="输入记录内容"
            onChange={(e) => write({ ...entry, text: e.target.value })}
          />
        </label>
        <button className="primary mt-3">确认保存</button>
      </form>
      {(archive[kind] || []).map((x: Row) => (
        <div key={x.id} className="line">
          <span>
            {x.text}
            <small>{new Date(x.at).toLocaleString()}</small>
          </span>
          <div className="buttons">
            <button onClick={() => write({ ...x, at: dt(new Date(x.at)) })}>
              编辑
            </button>
            <button
              aria-label="删除记录"
              onClick={() =>
                run(async () => {
                  await api(
                    "/records/" + kind + "/" + x.id,
                    undefined,
                    "DELETE",
                  );
                  await refresh();
                })
              }
            >
              <Trash2 />
            </button>
          </div>
        </div>
      ))}
    </section>
  );
  return (
    <div className="shell">
      <nav>
        <div className="brand">
          <i>
            <Logo />
          </i>
          小芽<span>儿童健康观察</span>
        </div>
        {nav.map(([name, Icon]) => (
          <button
            key={name}
            className={page === name ? "selected" : ""}
            onClick={() => go(name)}
          >
            <Icon />
            {name}
          </button>
        ))}
        <div className="foot">
          <ShieldCheck />
          本机运行<small>课程研究原型 · 未临床验证</small>
        </div>
      </nav>
      <main>
        <header>
          <strong>{page === "首页" ? "健康概览" : title}</strong>
          <div className="buttons">
            {guest ? (
              <button disabled={busy} onClick={() => run(() => load())}>
                退出访客并清除
              </button>
            ) : (
              <button
                disabled={busy}
                className="ghost"
                onClick={() => profile("访客模式")}
              >
                <UserRound />
                访客模式
              </button>
            )}
            <button
              disabled={busy}
              className="profile"
              onClick={() => open("切换儿童")}
            >
              <b>{who.nickname?.[0] || "+"}</b>
              {who.nickname || "选择儿童"}
              <ChevronDown />
            </button>
          </div>
        </header>
        <div className="wrap">
          <div className="note">
            <ShieldCheck />
            仅限合成病例演示，请勿输入真实儿童信息 ·{" "}
            {guest ? "访客不保存记录" : "未经临床验证"}
          </div>
          {error && !modal && (
            <div role="alert" className="alert">
              {error}
            </div>
          )}
          {due.length > 0 && !guest && (
            <button
              className="alert"
              onClick={() => {
                group("reminders");
                go("健康档案");
              }}
            >
              复测提醒 · {due[0].text}
            </button>
          )}
          {active && !["预检中", "模拟面板"].includes(page) && (
            <button className="resume" onClick={() => go("预检中")}>
              有一项预检进行中，继续 <ArrowRight />
            </button>
          )}
          {page === "健康事件" && detail.episode && !guest && (
            <Episode
              key={detail.episode.id}
              {...{
                data: detail,
                api,
                run,
                reload,
                save,
                busy,
                resume,
                remove,
                download: downloadOriginal,
                back: () => go("首页"),
              }}
            />
          )}
          {page === "首页" && (
            <>
              <section className="hero">
                <div>
                  <div className="eyebrow">
                    <span />{" "}
                    {new Date().toLocaleDateString("zh-CN", {
                      month: "long",
                      day: "numeric",
                      weekday: "long",
                    })}
                  </div>
                  <h1>
                    {who.nickname
                      ? who.nickname + "，你好"
                      : "今天，感觉怎么样？"}
                  </h1>
                  <p>
                    {who.id ? age(who.birth) + " · " : ""}
                    从孩子的表现开始，记录这一次变化。
                  </p>
                  <div className="buttons">
                    <button
                      className="primary"
                      disabled={busy}
                      onClick={() => run(() => begin())}
                    >
                      <Stethoscope />
                      我先描述情况
                      <ArrowRight />
                    </button>
                    <button
                      disabled={busy}
                      onClick={() => run(() => begin(false, false, true))}
                    >
                      <Activity />
                      我先做检测
                    </button>
                  </div>
                </div>
                <Sprout />
              </section>
              {!guest && <details className="box">
                <summary style={{cursor:"pointer"}}>合成病例体验中心　·　小芽 3.1</summary>
                <p>选择一个起点，会新建独立的合成档案，发送首句并实时评估。请勿输入真实儿童信息。</p>
                <div className="buttons">{([
                  ["11 岁半 · 咳嗽",138,"孩子最近一直咳嗽",[]],
                  ["9 岁 · 腹痛",108,"今天一直肚子疼",[]],
                  ["7 岁 · 腹泻",84,"拉肚子三次，没有呕吐",[]],
                  ["4 岁 · 已测温",48,"昨天咳嗽，呼吸正常，体温36.6℃，同班接触甲流",[]],
                  ["5 岁 · 暂缺血氧仪",60,"孩子安静时呼吸增快",["spo2"]],
                  ["8 个月 · 婴儿观察",8,"宝宝今天开始咳嗽",[]]
                ] as [string,number,string,string[]][]).map(([title,m,text,u])=><button key={title} disabled={busy} onClick={()=>run(()=>tryCase(m,text,u))}>{title}</button>)}</div>
                <p>{busy?"正在创建合成档案并核对本轮信息…":<a href="/quality" target="_blank" rel="noreferrer">查看质量报告与历史回放 ↗</a>}</p>
              </details>}
              {who.id && (
                <div className="between entryExtras">
                  <small>
                    {guest
                      ? "访客临时观察 · 退出清除"
                      : "每次生病独立记录，两个入口共用同一健康事件"}
                  </small>
                  <div className="buttons">
                    {!guest && (
                      <button
                        className="link"
                        disabled={busy}
                        onClick={() =>
                          run(() => begin(false, false, false, true))
                        }
                      >
                        新建健康事件
                      </button>
                    )}
                    <button
                      className="link"
                      disabled={busy || !!active}
                      onClick={() => run(() => begin(true))}
                    >
                      单项检测
                    </button>
                  </div>
                </div>
              )}
              {who.id && !guest && (
                <EpisodeList
                  compact
                  archive={archive}
                  open={openEvent}
                  baseline={baseline}
                />
              )}
              {!who.id && (
                <section className="box between">
                  <div>
                    <h2>选择一个合成档案</h2>
                    <p>可直接体验 3 岁儿童病例，也可自行新建。</p>
                  </div>
                  <div className="buttons">
                    <button onClick={() => profile("新建档案")}>
                      <Plus />
                      新建
                    </button>
                    <button
                      disabled={busy}
                      className="primary"
                      onClick={() =>
                        run(async () => {
                          let d = new Date();
                          d.setFullYear(d.getFullYear() - 3);
                          const c = await api("/children", {
                            birth: dt(d).slice(0, 10),
                            nickname: "芽芽",
                            synthetic: true,
                          });
                          await load(c.id);
                        })
                      }
                    >
                      使用示例档案
                    </button>
                  </div>
                </section>
              )}
              <div className="between">
                <h2>最近测量</h2>
                <button className="link" onClick={() => go("健康档案")}>
                  查看趋势
                  <ChevronRight />
                </button>
              </div>
              <div className="metrics">
                {(
                  [
                    ["temperature", Thermometer],
                    ["heart_rate", Heart],
                    ["spo2", Wind],
                  ] as const
                ).map(([k, Icon]) => {
                  const x = readings.filter((v) => v.type === k).at(-1);
                  return (
                    <button
                      className={"metric " + k}
                      key={k}
                      onClick={() => {
                        graph(k);
                        go("健康档案");
                      }}
                    >
                      <div>
                        <i>
                          <Icon />
                        </i>
                        {names[k]}
                      </div>
                      <strong>
                        {x?.value ?? "—"} <small>{units[k]}</small>
                      </strong>
                      <small>
                        {x
                          ? source[x.source] + " · " + quality[x.quality]
                          : "暂无测量记录"}
                      </small>
                    </button>
                  );
                })}
              </div>
              <section className="box">
                <div className="between">
                  <h2>最近报告</h2>
                  <button className="link" onClick={() => go("预检报告")}>
                    全部报告
                    <ChevronRight />
                  </button>
                </div>
                {reports.length ? (
                  <button
                    className="line"
                    onClick={() => {
                      show(reports[0]);
                      go("报告详情");
                    }}
                  >
                    {reports[0].date}　{reports[0].risk}
                    <ChevronRight />
                  </button>
                ) : (
                  <div className="empty">
                    <FileText />
                    完成预检后，可在这里查看报告
                  </div>
                )}
              </section>
              {danger}
            </>
          )}
          {page === "预检中" && (
            <>
              {danger}
              {!state.single && (
                <div className="box phase">
                  <div className="between">
                    <b>
                      本次健康事件 ·{" "}
                      {state.free_measure
                        ? "自主检测"
                        : state.step === "measure"
                          ? "等待检测"
                          : "主动问询"}
                    </b>
                    {!state.pair_pending && (
                      <button
                        disabled={busy}
                        onClick={() =>
                          run(() => switchEntry(!state.free_measure))
                        }
                      >
                        {state.free_measure ? "切换到描述" : "切换到检测"}
                      </button>
                    )}
                  </div>
                  {state.action_card && !state.free_measure && (
                    <small>
                      {state.action_card.actor} · {state.action_card.reason}　
                      {state.action_card.benefit}
                    </small>
                  )}
                  {state.free_measure && (
                    <p>
                      任选一项即可。结果将交给小芽复核并接续问询。抗原仅限录入已有的合成结果。
                    </p>
                  )}
                  {state.measurements.length > 0 &&
                    state.step !== "measure" && (
                      <Readings items={state.measurements} />
                    )}
                </div>
              )}
              {danger}
              <section className="box">
                <div className="between">
                  <h2>
                    {who.nickname} · {state.age}
                  </h2>
                  <small>
                    {state.step === "measure"
                      ? "等待检测"
                      : state.turns.length
                        ? "问询 " +
                          Math.min((state.questions ?? 0) + 1, state.question_budget ?? 5) +
                          " / " + (state.question_budget ?? 5)
                        : "描述不适"}
                  </small>
                </div>
                {state.turns.map((r: Row, i: number) => (
                  <div key={i} className="bubble">
                    <p>{r.question}</p>
                    <span>{r.answer}</span>
                  </div>
                ))}
                {state.notice && <p className="alert">{state.notice}</p>}
                {Object.values(state.reported || {}).map((v: any) => (
                  <p key={v.type} className="tag">
                    家长报告 · {names[v.type]} {v.value} {v.unit}（未核实）
                  </p>
                ))}
                {state.prompt && (
                  <>
                    <h3>{state.prompt}</h3>
                    <div className="buttons">
                      {state.options.map((x: string) => (
                        <button disabled={busy} key={x} onClick={() => send(x)}>
                          {x}
                        </button>
                      ))}
                    </div>
                  </>
                )}
                {input}
                <small role="status">
                  {busy
                    ? "正在核对本轮信息…"
                    : "模型 · " +
                      (state.model.failure?"功能受限 · "+state.model.status:state.model.status) +
                      " " +
                      (state.model.model || "")}
                </small>
                {state.确认.length > 0 && (
                  <small>
                    已记录　{state.确认.join("、")}　{state.answers.duration}
                  </small>
                )}
                {state.model.accepted?.ask === state.step && (
                  <small>
                    本轮问询由模型从待补信息中选择，已核对依据{" "}
                    {state.model.proposal?.cite}
                  </small>
                )}
                {!!state.否认?.length && (
                  <small>明确否认　{state.否认.join("、")}</small>
                )}
                {state.suspected.length > 0 && (
                  <small>
                    模型待核实，未计入判断　{state.suspected.join("、")}
                  </small>
                )}
                {busy && (
                  <button
                    className="emergency"
                    onClick={async () => {
                      try {
                        await accept(
                          await api("/encounters/" + state.id + "/messages", {
                            text: "有危险信号",
                          }),
                        );
                      } catch {
                        warn("无法连接，请立即拨打120或就近急诊");
                      }
                    }}
                  >
                    有危险信号，立即中断
                  </button>
                )}
              </section>
              {state.step === "measure" && meter}
            </>
          )}
          {!guest && state.id && ["预检中","报告详情"].includes(page) && location.search==="?dev=1" && <Inspector key={state.id} child={who.id} episode={state.id} rev={state.revision}/>}
          {page === "模拟面板" && (
            <>
              {danger}
              <section className="box">
                <h2>
                  <MonitorSmartphone />
                  设备连接
                </h2>
                {devices.map((d) => (
                  <div className="line" key={d.id}>
                    {d.name}
                    <span className="tag">
                      {d.connected
                        ? d.source === "device"
                          ? "外接在线"
                          : "模拟在线"
                        : "未连接"}
                    </span>
                  </div>
                ))}
                {state.step !== "measure" && (
                  <button
                    className="primary mt-4"
                    disabled={busy}
                    onClick={() => run(() => begin(true, true))}
                  >
                    {active ? "先完成安全问询" : "开始模拟检测"}
                  </button>
                )}
              </section>
              {state.step === "measure" && (
                <>
                  {input}
                  {meter}
                </>
              )}
            </>
          )}
          {page === "健康档案" &&
            (!who.id || guest ? (
              <section className="box">
                {guest ? (
                  "访客不保存档案，退出后可新建。"
                ) : (
                  <button onClick={() => profile("新建档案")}>新建档案</button>
                )}
              </section>
            ) : (
              <>
                <EpisodeList
                  archive={archive}
                  open={openEvent}
                  baseline={baseline}
                />
                <section className="box">
                  <div className="between">
                    <h2>
                      {who.nickname} · {age(who.birth)}
                    </h2>
                    <button onClick={() => profile("编辑档案")}>
                      编辑档案
                    </button>
                  </div>
                  <p>
                    {who.birth}　{who.sex}　{who.height || "—"} cm　
                    {who.weight || "—"} kg
                  </p>
                  <div className="buttons">
                    <button onClick={() => save(archive)}>
                      <Download />
                      导出档案
                    </button>
                    <button
                      onClick={() => {
                        if (confirm("永久删除此合成档案及全部关联记录？"))
                          run(async () => {
                            await api(
                              "/children/" + who.id,
                              undefined,
                              "DELETE",
                            );
                            await load();
                          });
                      }}
                    >
                      <Trash2 />
                      删除档案
                    </button>
                  </div>
                </section>
                <section className="box">
                  <div className="between">
                    <h2>
                      <HeartPulse />
                      测量趋势
                    </h2>
                    <select
                      aria-label="趋势项目"
                      value={trend}
                      onChange={(e) => graph(e.target.value)}
                    >
                      {Object.keys(units).map((k) => (
                        <option key={k} value={k}>
                          {names[k]}
                        </option>
                      ))}
                    </select>
                  </div>
                  {chart.length > 1 && (
                    <svg viewBox="0 0 520 120" className="chart">
                      <polyline
                        points={points.map((p) => p.join(",")).join(" ")}
                        stroke="#207d69"
                        strokeWidth="2.5"
                        fill="none"
                      />
                      {points.map(([x, y], i) => (
                        <g key={i}>
                          <circle cx={x} cy={y} r="4" fill="#207d69" />
                          <text
                            x={x}
                            y={y - 10}
                            textAnchor="middle"
                            fontSize="11"
                          >
                            {ys[i]}
                          </text>
                        </g>
                      ))}
                    </svg>
                  )}
                  <p>按时间排列，最多显示最近 12 条有效标记的记录。</p>
                  <Readings items={chart} />
                  {!chart.length && <small>暂无此项有效记录</small>}
                </section>
                {manage}
              </>
            ))}
          {page === "预检报告" && (
            <section className="box">
              <h2>历史报告</h2>
              {(guest && state.report ? [state.report] : reports).map(
                (r: Row, i: number) => (
                  <button
                    key={i}
                    className="line"
                    onClick={() => {
                      show(r);
                      go("报告详情");
                    }}
                  >
                    <span>
                      {r.risk}
                      <small>
                        {r.date} · {r.direction}
                      </small>
                    </span>
                    <ChevronRight />
                  </button>
                ),
              )}
              {!reports.length && !(guest && state.report) && (
                <div className="empty">
                  <FileText />
                  暂无报告
                </div>
              )}
            </section>
          )}
          {page === "报告详情" && (
            <>
              <section
                className={
                  "box result " + (report.risk === "紧急就医" ? "urgent" : "")
                }
              >
                <small>{report.prototype}</small>
                <h1>{report.risk}</h1>
                <h3>{report.next}</h3>
                <p>
                  {report.department} · {report.age} · {report.date}
                </p>
              </section>
              {!guest &&
                archive.health_episodes?.some(
                  (e: Row) => e.id === report.id,
                ) && (
                  <div className="box between phase">
                    <div>
                      <b>继续这次健康事件</b>
                      <small>就医摘要 · 医院报告 · 康复追踪 · 归档</small>
                    </div>
                    <button
                      className="primary"
                      disabled={busy}
                      onClick={() => openEvent(report.id)}
                    >
                      查看健康事件 <ArrowRight />
                    </button>
                  </div>
                )}
              <section className="box">
                <h2>症状与测量</h2>
                <p>{report.direction}</p>
                {report.support.map((x: Row, i: number) => (
                  <div key={i} className="line">
                    {x.question}
                    <b>{x.answer}</b>
                  </div>
                ))}
                <Readings items={report.measurements} />
                <Analysis report={report} names={names} />
                <p>{report.against}</p>
                {report.history?.length > 0 && (
                  <details>
                    <summary>相关档案记录</summary>
                    <p>{report.history.join("、")}</p>
                  </details>
                )}
                {state.report === report && (
                  <small>
                    模型 · {state.model.failure?"功能受限 · ":""}{state.model.status} {state.model.model}{" "}
                    {state.model.ms != null && state.model.ms + " ms"}
                  </small>
                )}
                <h3>尚未确认</h3>
                <p>
                  {report.unknown
                    .map((x: string) => names[x] || x)
                    .join("；") || "现有记录不能排除疾病"}
                </p>
                {danger}
                <details>
                  <summary>
                    查看指南摘要与适用范围（{report.refs.length}）
                  </summary>
                  {report.refs.map((x: Row) => (
                    <p key={x.id}>
                      <a href={x.url} rel="noreferrer" target="_blank">
                        {x.title}
                      </a>
                      <small>
                        {x.id} · {x.body} {x.kind === "原文短引" && x.license}
                        <br />
                        {x.version} · {x.section} · {x.region} · {x.min_month}{" "}
                        至未满 {x.max_exclusive} 个月 · {x.review}
                      </small>
                    </p>
                  ))}
                </details>
              </section>
              <div className="buttons noPrint">
                <button onClick={() => window.print()}>
                  <Printer />
                  打印报告
                </button>
                {!guest && (
                  <>
                    <button onClick={() => save(report)}>
                      <Download />
                      导出报告
                    </button>
                    {report.risk !== "紧急就医" && (
                      <button
                        onClick={() => {
                          group("reminders");
                          write({ text: "复测", at: dt() });
                          go("健康档案");
                        }}
                      >
                        <Clock3 />
                        添加复测提醒
                      </button>
                    )}
                  </>
                )}
                <button disabled={busy} onClick={() => go("首页")}>
                  返回首页
                </button>
              </div>
            </>
          )}
          {page === "设置" && !guest && (
            <Console api={api} run={run} busy={busy} />
          )}
          {page === "设置" && (
            <section className="box">
              <h2>运行与隐私</h2>
              {bulletin.title && (
                <p>
                  <a href={bulletin.source} rel="noreferrer" target="_blank">
                    {bulletin.title}
                  </a>
                  <small>
                    {bulletin.region} · {bulletin.cached} 缓存 ·
                    已过期，仅供查阅，不代表本地流行情况，不参与评估。
                  </small>
                </p>
              )}
              <p>
                仅限本机合成数据。档案保存在本机
                SQLite，未加密。访客使用内存，不上传文件，不使用模型，不保存历史。
              </p>
              <p>
                专业模型提出候选，安全规则独立复核。结果按实际调用显示，失败时使用规则。没有接入真实医疗设备。
              </p>
              <p>
                复测提醒只在网页打开并选中相应档案时显示。语音输入暂未启用，请使用文字。
              </p>
              {!guest && "speechSynthesis" in window && (
                <button
                  onClick={() => {
                    voice(!sound);
                    if (!sound) speak("播报已开启");
                    else speechSynthesis.cancel();
                  }}
                >
                  <Volume2 />
                  {sound ? "关闭播报" : "开启播报"}
                </button>
              )}
              <p>
                <a href="/docs" target="_blank" rel="noreferrer">
                  独立 API 文档
                </a>
              </p>
            </section>
          )}
        </div>
      </main>
      {modal && (
        <div className="back">
          <section role="dialog" aria-label={modal} className="box modal">
            <div className="between">
              <h2>{modal}</h2>
              <button onClick={() => open("")}>关闭</button>
            </div>
            {error && <div className="alert">{error}</div>}
            {modal === "切换儿童" ? (
              <>
                {children.map((c) => (
                  <button
                    key={c.id}
                    className="line"
                    onClick={() => run(() => switchTo(c))}
                  >
                    {c.nickname} · {age(c.birth)}
                    <ChevronRight />
                  </button>
                ))}
                <button
                  className="primary mt-4"
                  onClick={() => profile("新建档案")}
                >
                  <Plus />
                  新建档案
                </button>
              </>
            ) : (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  run(async () => {
                    const payload = {
                      nickname: form.nickname,
                      birth: form.birth,
                      sex: form.sex,
                      height: Number(form.height) || null,
                      weight: Number(form.weight) || null,
                      synthetic: true,
                    };
                    if (modal === "访客模式")
                      await switchTo({
                        ...payload,
                        ...(await api("/guests", payload)),
                      });
                    else {
                      const c = await api(
                        "/children" + (form.id ? "/" + form.id : ""),
                        payload,
                        form.id ? "PUT" : "POST",
                      );
                      await load(c.id);
                    }
                  });
                }}
              >
                <p>
                  {modal === "访客模式"
                    ? "退出即清除，请使用虚构出生日期。"
                    : "仅填写合成儿童资料。"}
                </p>
                {modal !== "访客模式" && (
                  <label>
                    昵称
                    <input
                      required
                      maxLength={16}
                      value={form.nickname}
                      onChange={(e) =>
                        edit({ ...form, nickname: e.target.value })
                      }
                    />
                  </label>
                )}
                <label>
                  出生日期
                  <input
                    type="date"
                    required
                    max={dt().slice(0, 10)}
                    value={form.birth}
                    onChange={(e) => edit({ ...form, birth: e.target.value })}
                  />
                </label>
                {modal !== "访客模式" && (
                  <div className="fields">
                    <label>
                      性别
                      <select
                        value={form.sex}
                        onChange={(e) => edit({ ...form, sex: e.target.value })}
                      >
                        {["未填", "男", "女"].map((v) => (
                          <option key={v}>{v}</option>
                        ))}
                      </select>
                    </label>
                    {["height", "weight"].map((k) => (
                      <label key={k}>
                        {k === "height" ? "身高 cm" : "体重 kg"}
                        <input
                          type="number"
                          step="any"
                          min="0.01"
                          value={form[k] || ""}
                          onChange={(e) =>
                            edit({ ...form, [k]: e.target.value })
                          }
                        />
                      </label>
                    ))}
                  </div>
                )}
                <button className="primary mt-5" disabled={busy}>
                  {modal === "访客模式" ? "进入访客模式" : "保存合成档案"}
                </button>
              </form>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
