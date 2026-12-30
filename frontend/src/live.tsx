import React, { useEffect, useRef, useState } from "react";
import {
  ArrowUp,
  Cloud,
  CloudDrizzle,
  CloudFog,
  CloudLightning,
  CloudRain,
  CloudSun,
  Droplets,
  Moon,
  RefreshCw,
  RotateCcw,
  Sun,
  Thermometer,
  Wind,
} from "lucide-react";
import { api } from "./api";
import { currency, number } from "./i18n";
import type { Lang, Plan } from "./types";

type T = (text: string) => string;

/* ---------- Weather ---------- */

type WeatherData = {
  available: boolean;
  current?: {
    time: string;
    temperature_2m: number;
    apparent_temperature?: number;
    relative_humidity_2m: number;
    precipitation: number;
    wind_speed_10m?: number;
    weather_code?: number;
    is_day?: number;
  };
  daily?: {
    time: string[];
    temperature_2m_max: number[];
    temperature_2m_min: number[];
    precipitation_sum: number[];
    precipitation_probability_max?: (number | null)[];
    weather_code?: number[];
  };
  fetched_at?: string;
  stale?: boolean;
  warning: string;
};

// WMO weather interpretation codes used by Open-Meteo.
export function weatherKind(code?: number, day = true) {
  if (code === undefined || code === null)
    return { label: "Weather", Icon: CloudSun };
  if (code === 0) return { label: "Clear sky", Icon: day ? Sun : Moon };
  if (code <= 2) return { label: "Partly cloudy", Icon: CloudSun };
  if (code === 3) return { label: "Overcast", Icon: Cloud };
  if (code <= 48) return { label: "Fog", Icon: CloudFog };
  if (code <= 57) return { label: "Drizzle", Icon: CloudDrizzle };
  if (code <= 67 || (code >= 80 && code <= 82))
    return { label: "Rain", Icon: CloudRain };
  if (code <= 77 || code === 85 || code === 86)
    return { label: "Snow", Icon: Cloud };
  return { label: "Thunderstorm", Icon: CloudLightning };
}

const REFRESH_MS = 10 * 60 * 1000;

function timeLabel(iso: string | undefined, lang: Lang) {
  if (!iso) return "";
  return new Date(iso).toLocaleTimeString(lang === "te" ? "te-IN" : "en-IN", {
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function WeatherCard({
  district,
  t,
  lang,
  children,
}: {
  district: string;
  t: T;
  lang: Lang;
  children?: React.ReactNode;
}) {
  const [data, setData] = useState<WeatherData | null>(null);
  const [loading, setLoading] = useState(false);
  const request = useRef(0);
  const load = React.useCallback(
    (refresh = false) => {
      const id = ++request.current;
      setLoading(true);
      api<WeatherData>(
        "/weather/" +
          encodeURIComponent(district) +
          (refresh ? "?refresh=true" : ""),
      )
        .then((value) => {
          if (id === request.current) setData(value);
        })
        .catch(() => {
          if (id === request.current)
            setData({
              available: false,
              warning: "Weather service unavailable.",
            });
        })
        .finally(() => {
          if (id === request.current) setLoading(false);
        });
    },
    [district],
  );
  useEffect(() => {
    setData(null);
    load();
    const timer = window.setInterval(() => load(), REFRESH_MS);
    const onFocus = () => document.visibilityState === "visible" && load();
    document.addEventListener("visibilitychange", onFocus);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", onFocus);
    };
  }, [load]);
  const now = data?.current;
  const kind = weatherKind(now?.weather_code, now?.is_day !== 0);
  const days = data?.daily;
  const weekday = (d: string) =>
    new Date(d + "T12:00:00").toLocaleDateString(
      lang === "te" ? "te-IN" : "en-IN",
      { weekday: "short" },
    );
  return (
    <section className="panel weather-panel" aria-live="polite">
      <header className="card-head">
        <div>
          <h2>{t("Weather")}</h2>
          <p className="muted">
            {district}
            {data?.fetched_at &&
              ` · ${t("Updated")} ${timeLabel(data.fetched_at, lang)}`}
          </p>
        </div>
        <button
          className="icon-button"
          aria-label={t("Refresh weather")}
          title={t("Refresh weather")}
          onClick={() => load(true)}
          disabled={loading}
        >
          <RefreshCw size={16} className={loading ? "spin" : ""} />
        </button>
      </header>
      {!data && <div className="skeleton weather-skeleton" />}
      {data?.available && now && (
        <>
          <div className="weather-now">
            <kind.Icon size={44} strokeWidth={1.5} className="weather-icon" />
            <div>
              <div className="weather-temp">
                {now.temperature_2m == null
                  ? "—"
                  : `${Math.round(now.temperature_2m)}°`}
              </div>
              <div className="weather-label">{t(kind.label)}</div>
            </div>
            <dl className="weather-facts">
              {now.apparent_temperature !== undefined && (
                <div>
                  <dt>
                    <Thermometer size={14} /> {t("Feels like")}
                  </dt>
                  <dd>{Math.round(now.apparent_temperature)}°C</dd>
                </div>
              )}
              <div>
                <dt>
                  <Droplets size={14} /> {t("Humidity")}
                </dt>
                <dd>{number(now.relative_humidity_2m)}%</dd>
              </div>
              {now.wind_speed_10m !== undefined && (
                <div>
                  <dt>
                    <Wind size={14} /> {t("Wind")}
                  </dt>
                  <dd>{number(now.wind_speed_10m)} km/h</dd>
                </div>
              )}
              <div>
                <dt>
                  <CloudRain size={14} /> {t("Rainfall")}
                </dt>
                <dd>{number(now.precipitation)} mm</dd>
              </div>
            </dl>
          </div>
          {days && (
            <ol className="forecast-strip">
              {days.time.map((d, i) => {
                const k = weatherKind(days.weather_code?.[i]);
                const chance = days.precipitation_probability_max?.[i];
                return (
                  <li key={d} title={t(k.label)}>
                    <span className="day">
                      {i === 0 ? t("Today") : weekday(d)}
                    </span>
                    <k.Icon size={20} strokeWidth={1.6} />
                    <span className="hi">
                      {Math.round(days.temperature_2m_max[i])}°
                    </span>
                    <span className="lo">
                      {Math.round(days.temperature_2m_min[i])}°
                    </span>
                    <span className="rain">
                      {chance !== null && chance !== undefined
                        ? `${chance}%`
                        : `${number(days.precipitation_sum[i])} mm`}
                    </span>
                  </li>
                );
              })}
            </ol>
          )}
        </>
      )}
      {data && !data.available && (
        <p className="empty-inline">{t("Weather unavailable")}</p>
      )}
      <p className="fine-print">
        {t(data?.warning ?? "")}{" "}
        {data?.available && t("Refreshes every 10 minutes.")}
      </p>
      {children}
    </section>
  );
}

/* ---------- Live mandi prices ---------- */

type MandiRecord = {
  crop: string;
  district: string;
  market: string;
  variety: string;
  date: string;
  modal_price: number;
  min_price: number;
  max_price: number;
};

const median = (values: number[]) => {
  const v = [...values].sort((a, b) => a - b);
  const mid = Math.floor(v.length / 2);
  return v.length % 2 ? v[mid] : (v[mid - 1] + v[mid]) / 2;
};

export function LiveMandi({
  t,
  cropName,
  district,
}: {
  t: T;
  cropName: (id: string) => string;
  district: string;
}) {
  const [data, setData] = useState<{
    available: boolean;
    records?: MandiRecord[];
    updated?: string;
    latest_report?: string;
    stale?: boolean;
    warning?: string;
  } | null>(null);
  const [loading, setLoading] = useState(false);
  const load = React.useCallback((refresh = false) => {
    setLoading(true);
    api<NonNullable<typeof data>>(
      "/mandi/live" + (refresh ? "?refresh=true" : ""),
    )
      .then(setData)
      .catch(() => setData({ available: false }))
      .finally(() => setLoading(false));
  }, []);
  useEffect(() => {
    load();
    const timer = window.setInterval(() => load(), 30 * 60 * 1000);
    return () => window.clearInterval(timer);
  }, [load]);
  const crops = ["paddy", "maize", "cotton", "chilli", "groundnut"];
  const rows = crops.map((crop) => {
    const matching = (data?.records ?? []).filter((r) => r.crop === crop);
    const date = matching
      .map((r) => r.date)
      .sort()
      .at(-1);
    const records = matching.filter((r) => r.date === date);
    const local = records.filter(
      (r) => r.district?.toLowerCase() === district.toLowerCase(),
    );
    return {
      crop,
      count: new Set(records.map((r) => `${r.district}/${r.market}`)).size,
      date,
      median: records.length ? median(records.map((r) => r.modal_price)) : null,
      low: records.length ? Math.min(...records.map((r) => r.min_price)) : null,
      high: records.length
        ? Math.max(...records.map((r) => r.max_price))
        : null,
      local: local.length ? median(local.map((r) => r.modal_price)) : null,
    };
  });
  const date = data?.latest_report;
  return (
    <section className="panel">
      <header className="card-head">
        <div>
          <h2>{t("Latest mandi prices")}</h2>
          <p className="muted">
            {t("Telangana APMCs")} · ₹/{t("quintal")}
            {date && ` · ${date}`}
          </p>
        </div>
        <button
          className="icon-button"
          aria-label={t("Refresh prices")}
          title={t("Refresh prices")}
          onClick={() => load(true)}
          disabled={loading}
        >
          <RefreshCw size={16} className={loading ? "spin" : ""} />
        </button>
      </header>
      {!data && <div className="skeleton table-skeleton" />}
      {data && !data.available && (
        <p className="empty-inline">
          {t(data.warning || "Live mandi prices are unavailable right now.")}
        </p>
      )}
      {data?.available && data.stale && (
        <p className="empty-inline">
          {t(data.warning || "Last successful market update")}
        </p>
      )}
      {data?.available && (
        <div className="table-scroll">
          <table className="data-table mandi-table">
            <thead>
              <tr>
                <th>{t("Crop")}</th>
                <th className="num">{t("Reported median")}</th>
                <th className="num mandi-range">{t("Range")}</th>
                <th className="num">{district}</th>
                <th className="num mandi-count">{t("Markets")}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.crop}>
                  <td>
                    {cropName(r.crop)}
                    {r.date && (
                      <small className="market-report-date">{r.date}</small>
                    )}
                  </td>
                  <td className="num strong">
                    {r.median === null ? "—" : currency(r.median)}
                    {r.low !== null && <small className="mobile-mandi-detail">{currency(r.low)}–{currency(r.high)}</small>}
                  </td>
                  <td className="num muted mandi-range">
                    {r.low === null
                      ? "—"
                      : `${currency(r.low)} – ${currency(r.high)}`}
                  </td>
                  <td className="num">
                    {r.local === null ? "—" : currency(r.local)}
                    {r.count > 0 && <small className="mobile-mandi-detail">{r.count} {t("Markets")}</small>}
                  </td>
                  <td className="num muted mandi-count">{r.count || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="fine-print">
        {t(
          "AGMARKNET via data.gov.in. Each crop uses its latest reported date; a dash means no matching report.",
        )}
      </p>
    </section>
  );
}

/* ---------- Assistant ---------- */

type Message = { role: "user" | "assistant"; text: string; mode?: string };

function inline(text: string) {
  // Minimal, safe markdown: **bold** only; everything else is plain text.
  return text
    .split(/(\*\*[^*]+\*\*)/g)
    .map((part, i) =>
      part.startsWith("**") && part.endsWith("**") ? (
        <strong key={i}>{part.slice(2, -2)}</strong>
      ) : (
        <React.Fragment key={i}>{part}</React.Fragment>
      ),
    );
}

export function RichText({ text }: { text: string }) {
  const blocks: React.ReactNode[] = [];
  let list: string[] = [];
  const flush = () => {
    if (list.length)
      blocks.push(
        <ul key={blocks.length}>
          {list.map((item, i) => (
            <li key={i}>{inline(item)}</li>
          ))}
        </ul>,
      );
    list = [];
  };
  for (const raw of text.split("\n")) {
    const line = raw.trim();
    if (/^[*-]\s+/.test(line)) {
      list.push(line.replace(/^[*-]\s+/, ""));
      continue;
    }
    flush();
    if (line) blocks.push(<p key={blocks.length}>{inline(line)}</p>);
  }
  flush();
  return <>{blocks}</>;
}

export function AssistantChat({
  plan,
  t,
  lang,
}: {
  plan: Plan | null;
  t: T;
  lang: Lang;
}) {
  const storageKey =
    "agriplan-chat:" + (plan ? JSON.stringify(plan.profile) : "general");
  const [messages, setMessages] = useState<Message[]>(() => {
    try {
      return JSON.parse(sessionStorage.getItem(storageKey) || "[]");
    } catch {
      return [];
    }
  });
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const thread = useRef<HTMLDivElement>(null);
  useEffect(() => {
    sessionStorage.setItem(storageKey, JSON.stringify(messages.slice(-20)));
    thread.current?.scrollTo({
      top: thread.current.scrollHeight,
      behavior: "smooth",
    });
  }, [messages, busy]);
  const send = async (q: string) => {
    const text = q.trim();
    if (!text || busy) return;
    const history = messages
      .slice(-8)
      .map(({ role, text }) => ({ role, text: text.slice(0, 3900) }));
    setQuestion("");
    setMessages((old) => [...old, { role: "user", text }]);
    setBusy(true);
    try {
      const response = await api<{ answer: string; mode: string }>(
        "/assistant",
        {
          question: text,
          profile: plan?.profile ?? null,
          language: lang,
          history,
        },
      );
      setMessages((old) => [
        ...old,
        { role: "assistant", text: response.answer, mode: response.mode },
      ]);
    } catch (e) {
      setMessages((old) => [
        ...old,
        { role: "assistant", text: (e as Error).message, mode: "error" },
      ]);
    } finally {
      setBusy(false);
    }
  };
  const prompts =
    lang === "te"
      ? [
          "నాకు ఏ పంట మంచిది, ఎందుకు?",
          "ధర తగ్గితే నా లాభం ఎంత?",
          "ఈ వారం వాతావరణం విత్తడానికి అనుకూలమా?",
          "భూమిని ఎలా విభజించాలి?",
        ]
      : [
          "Which crop suits my farm best, and why?",
          "What happens to my profit if prices fall?",
          "Is this week's weather suitable for field work?",
          "How should I split my land between crops?",
        ];
  return (
    <section className="panel chat">
      <header className="card-head">
        <div>
          <h2>{t("AI assistant")}</h2>
          <p className="muted">
            {t(
              plan
                ? "Answers use your plan's figures, current weather and reported market data."
                : "Ask general agricultural questions. Create a farm plan for personalized figures.",
            )}
          </p>
        </div>
        {messages.length > 0 && (
          <button
            className="ghost"
            disabled={busy}
            onClick={() => {
              setMessages([]);
              sessionStorage.removeItem(storageKey);
            }}
          >
            <RotateCcw size={15} /> {t("New chat")}
          </button>
        )}
      </header>
      <div className="chat-thread" ref={thread}>
        {messages.length === 0 && (
          <div className="chat-intro">
            <p>
              {t(
                "Ask about crops, prices, costs, risk or weather for your farm.",
              )}
            </p>
            <div className="prompt-list">
              {prompts.map((p) => (
                <button key={p} disabled={busy} onClick={() => send(p)}>
                  {p}
                </button>
              ))}
            </div>
          </div>
        )}
        {messages.map((m, i) =>
          m.role === "user" ? (
            <div key={i} className="bubble user">
              {m.text}
            </div>
          ) : (
            <div
              key={i}
              className={`bubble assistant assistant-bubble ${m.mode === "error" ? "error" : ""}`}
            >
              <RichText text={m.text} />
              {m.mode && m.mode !== "error" && (
                <span className="bubble-meta">
                  {m.mode === "gemini"
                    ? t(
                        plan
                          ? "Gemini · plan context"
                          : "Gemini · general guidance",
                      )
                    : t(
                        plan
                          ? "Offline answer from planner calculations"
                          : "Offline guidance",
                      )}
                </span>
              )}
            </div>
          ),
        )}
        {busy && (
          <div className="bubble assistant typing" aria-label={t("Loading…")}>
            <span />
            <span />
            <span />
          </div>
        )}
      </div>
      <form
        className="chat-form"
        onSubmit={(e) => {
          e.preventDefault();
          send(question);
        }}
      >
        <textarea
          aria-label={t("Ask a question")}
          placeholder={t("Ask a question")}
          maxLength={500}
          rows={1}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              send(question);
            }
          }}
        />
        <button
          className="primary send"
          disabled={busy || !question.trim()}
          aria-label={t("Send")}
        >
          <ArrowUp size={18} />
        </button>
      </form>
    </section>
  );
}
