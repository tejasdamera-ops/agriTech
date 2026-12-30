import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Sprout,
  LayoutDashboard,
  ClipboardList,
  ChartNoAxesCombined,
  ChartColumn,
  Wallet,
  Layers,
  SlidersHorizontal,
  MessageCircle,
  Bookmark,
  Database,
  Menu,
  X,
  ArrowRight,
  Leaf,
  Droplets,
  ShieldCheck,
  CalendarDays,
  TrendingUp,
  AlertTriangle,
  CheckCircle2,
  ChevronRight,
  LandPlot,
  Save,
  ArrowUpRight,
  Home,
} from "lucide-react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  AreaChart,
  Area,
  Legend,
  PieChart,
  Pie,
  Cell,
} from "recharts";
import { api } from "./api";
import { AssistantChat, LiveMandi, WeatherCard } from "./live";
import { translator, currency, number } from "./i18n";
import type {
  Lang,
  Profile,
  Crop,
  Plan,
  District,
  Saved,
  Model,
  Source,
  Finance,
  YieldModel,
} from "./types";
import "./style.css";

const navigation = [
  ["home", "Home", Home],
  ["planner", "Plan crops", ClipboardList],
  ["dashboard", "Recommendations", LayoutDashboard],
  ["compare", "Compare crops", ChartColumn],
  ["market", "Market trends", ChartNoAxesCombined],
  ["profit", "Profit & risk", Wallet],
  ["allocation", "Diversification", Layers],
  ["scenario", "What-if simulator", SlidersHorizontal],
  ["assistant", "AI assistant", MessageCircle],
  ["saved", "Saved plans", Bookmark],
  ["data", "Data & methods", Database],
] as const;
const cropOptions = [
  ["maize", "Maize", "మొక్కజొన్న"],
  ["cotton", "Cotton (kapas)", "పత్తి"],
  ["chilli", "Chilli (dry)", "ఎండు మిరప"],
  ["paddy", "Paddy (unmilled)", "వరి"],
  ["groundnut", "Groundnut", "వేరుశెనగ"],
];
const palette = ["#317750", "#cf9252", "#86a678", "#d5b36e", "#75866a"];
const cropColor = (crop: string) =>
  palette[
    Math.max(
      0,
      cropOptions.findIndex((c) => c[0] === crop),
    )
  ];
const seasonForDate = (value: string): Profile["season"] | null => {
  const month = Number(value.slice(5, 7));
  if (month >= 5 && month <= 8) return "Kharif";
  if (month === 1 || month >= 10) return "Rabi";
  return null;
};
const defaultMarket = (district: string, districts: District[]) =>
  districts.find((d) => d.name === district && d.market === district)?.market ||
  districts.find((d) => d.name === district)?.market ||
  district;
const nextSeasonDate = (season: Profile["season"]) => {
  const today = new Date();
  const localDate = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}-${String(today.getDate()).padStart(2, "0")}`;
  if (seasonForDate(localDate) === season) return localDate;
  const target = new Date(
    today.getFullYear(),
    season === "Kharif" ? 5 : 10,
    10,
    12,
  );
  if (today > target) {
    target.setFullYear(target.getFullYear() + 1);
  }
  return target.toISOString().slice(0, 10);
};
const nextSowing = () => {
  const today = new Date(),
    year = today.getFullYear();
  const target = new Date(year, 5, 10, 12);
  if (today > target) target.setFullYear(year + 1);
  return target.toISOString().slice(0, 10);
};
const baseProfile: Profile = {
  district: "Warangal",
  market: "Warangal",
  village: "",
  acres: 5,
  sowing_date: nextSowing(),
  season: "Kharif",
  soil: "Loam",
  irrigation: "Assured",
  water: "Medium",
  budget: 190000,
  risk: "Medium",
  preferred: [],
  mode: "observed",
  nutrients: {},
  previous_crop: "",
};
const samples: Profile[] = [
  {
    ...baseProfile,
    acres: 2,
    budget: 65000,
    irrigation: "Limited",
    water: "Low",
    soil: "Red",
    risk: "Low",
  },
  { ...baseProfile },
  {
    ...baseProfile,
    preferred: ["maize", "cotton", "chilli"],
    budget: 450000,
    water: "High",
  },
  {
    ...baseProfile,
    acres: 3,
    budget: 120000,
    risk: "Low",
    district: "Khammam",
    market: "Khammam",
  },
];
const sampleLabels = [
  "Two acres • limited irrigation",
  "Five acres • moderate budget",
  "Maize, cotton and chilli",
  "Price-sensitive farmer",
];

function App() {
  const [lang, setLang] = useState<Lang>(() =>
    localStorage.getItem("agriplan-language") === "te" ? "te" : "en",
  );
  const t = translator(lang);
  const [page, setPage] = useState("home"),
    [menu, setMenu] = useState(false),
    [profile, setProfile] = useState<Profile>(baseProfile),
    [plan, setPlan] = useState<Plan | null>(null),
    [districts, setDistricts] = useState<District[]>([]),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [notice, setNotice] = useState(""),
    [selected, setSelected] = useState("maize");
  const [coverage, setCoverage] = useState<{
    price_records: number;
    first_date: string | null;
    last_date: string | null;
    markets: number | null;
    districts: number | null;
    price_model_usable: boolean;
  } | null>(null);
  const name = (c: Crop) => (lang === "te" ? c.te : c.name);
  const cropName = (id: string) => {
    const c = cropOptions.find((x) => x[0] === id);
    return c?.[lang === "te" ? 2 : 1] || id;
  };
  useEffect(() => {
    document.documentElement.lang = lang;
    localStorage.setItem("agriplan-language", lang);
  }, [lang]);
  useEffect(() => {
    api<District[]>("/districts")
      .then(setDistricts)
      .catch((e) => setError(e.message));
    api<NonNullable<typeof coverage>>("/coverage")
      .then(setCoverage)
      .catch(() => {});
  }, []);
  const go = (p: string) => {
    setPage(p);
    setMenu(false);
    setError("");
    setNotice("");
    window.scrollTo({ top: 0 });
  };
  const analyze = async (p: Profile = profile) => {
    setBusy(true);
    setError("");
    try {
      const result = await api<Plan>("/recommendations", {
        ...p,
        mode: "observed",
      });
      setPlan(result);
      setProfile(result.profile);
      setSelected(
        result.recommendations[0]?.crop || result.crops[0]?.crop || "maize",
      );
      go("dashboard");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const save = async () => {
    if (!plan) return;
    const label = window.prompt(
      t("Plan name"),
      `${plan.profile.district} · ${plan.profile.acres} ${t("Acres")}`,
    );
    if (!label?.trim()) return;
    try {
      await api("/plans", { name: label, profile: plan.profile });
      setNotice(t("Plan saved"));
    } catch (e) {
      setError((e as Error).message);
    }
  };
  const current =
    plan?.crops.find((c) => c.crop === selected) ||
    plan?.recommendations[0] ||
    plan?.crops[0];
  const protectedPage = ![
    "home",
    "planner",
    "saved",
    "data",
    "assistant",
  ].includes(page);
  const planChanged =
    !!plan && JSON.stringify(profile) !== JSON.stringify(plan.profile);
  return (
    <div className="app-shell">
      <aside className={`sidebar ${menu ? "open" : ""}`}>
        <button className="brand" onClick={() => go("home")}>
          <span className="brand-icon">
            <Sprout size={20} />
          </span>
          <span className="brand-name">
            AgriPlan <small>AI</small>
          </span>
        </button>
        <div className="nav-label">{t("Your workspace")}</div>
        <nav>
          {navigation.slice(0, 3).map(([id, label, Icon]) => (
            <button
              key={id}
              onClick={() => go(id)}
              className={page === id ? "active" : ""}
            >
              <Icon size={17} />
              {t(label)}
            </button>
          ))}
        </nav>
        <div className="nav-label">{t("Planning tools")}</div>
        <nav>
          {navigation.slice(3).map(([id, label, Icon]) => (
            <button
              key={id}
              onClick={() => go(id)}
              className={page === id ? "active" : ""}
            >
              <Icon size={17} />
              {t(label)}
            </button>
          ))}
        </nav>
        <div className="sidebar-foot">
          {t("Prices: AGMARKNET · Weather: Open-Meteo")}
        </div>
      </aside>
      {menu && (
        <button
          className="overlay"
          onClick={() => setMenu(false)}
          aria-label="Close menu"
        />
      )}
      <main>
        <header className="topbar">
          <button
            className="icon-button mobile-menu"
            onClick={() => setMenu(!menu)}
            aria-label="Open menu"
          >
            {menu ? <X /> : <Menu />}
          </button>
          <div className="breadcrumb">
            <span>Telangana</span>
            <ChevronRight size={14} />
            <b>{t(navigation.find((n) => n[0] === page)?.[1] || "Home")}</b>
          </div>
          <div className="header-right">
            <div className="language" aria-label="Language">
              <button
                className={lang === "en" ? "selected" : ""}
                onClick={() => setLang("en")}
              >
                EN
              </button>
              <button
                className={lang === "te" ? "selected" : ""}
                onClick={() => setLang("te")}
              >
                తెలుగు
              </button>
            </div>
          </div>
        </header>
        <div className="content">
          {plan?.provenance === "synthetic" && (
            <div className="data-banner">
              <AlertTriangle size={16} />
              <span>
                <strong>{t("Synthetic demo data")}</strong> ·{" "}
                {t(
                  "Synthetic market prices and illustrative costs. Use for demonstration only.",
                )}
              </span>
            </div>
          )}
          {error && (
            <div className="message error" role="alert">
              {error}
              <button onClick={() => setError("")} aria-label="Dismiss">
                <X size={17} />
              </button>
            </div>
          )}
          {notice && (
            <div className="message success">
              <CheckCircle2 size={18} />
              {notice}
            </div>
          )}
          {page === "home" && (
            <>
              <section className="home-hero">
                <div className="home-hero-content">
                  <p className="eyebrow">
                    {new Date().toLocaleDateString(
                      lang === "te" ? "te-IN" : "en-IN",
                      { weekday: "long", day: "numeric", month: "long" },
                    )}
                  </p>
                  <h1>{t("Plan your next season.")}</h1>
                  <p className="lede">
                    {t(
                      "Compare crops for your land using historical mandi prices, district yields and live weather.",
                    )}
                  </p>
                  <div className="hero-actions">
                    <label className="inline-select">
                      <span>{t("District")}</span>
                      <select
                        value={profile.district}
                        onChange={(e) =>
                          setProfile((p) => ({
                            ...p,
                            district: e.target.value,
                            market: defaultMarket(e.target.value, districts),
                          }))
                        }
                      >
                        {[...new Set(districts.map((d) => d.name))].map((d) => (
                          <option key={d}>{d}</option>
                        ))}
                      </select>
                    </label>
                    <button className="primary" onClick={() => go("planner")}>
                      {t("Start planning")}
                      <ArrowRight size={17} />
                    </button>
                    <button
                      className="secondary"
                      onClick={() => go("assistant")}
                    >
                      <MessageCircle size={17} />
                      {t("Ask the AI assistant")}
                    </button>
                  </div>
                  {coverage && coverage.price_records > 0 && (
                    <button className="archive-link" onClick={() => go("data")}>
                      <Database size={16} />
                      <span>
                        <b>
                          {number(coverage.price_records, 0)}{" "}
                          {t("historical price records")}
                        </b>
                        {coverage.first_date && coverage.last_date && (
                          <small>
                            {coverage.first_date.slice(0, 4)}–
                            {coverage.last_date.slice(0, 4)} · AGMARKNET
                            {coverage.districts
                              ? ` · ${coverage.districts} ${t("districts")}`
                              : ""}
                          </small>
                        )}
                      </span>
                      <ChevronRight size={16} />
                    </button>
                  )}
                </div>
                <div className="hero-photo">
                  <img
                    src="/images/telangana-field.webp"
                    alt={t(
                      "Illustration of a farmer walking through a maize field",
                    )}
                  />
                </div>
              </section>
              <div className="home-grid">
                <LiveMandi
                  t={t}
                  cropName={cropName}
                  district={profile.district}
                />
                <WeatherCard district={profile.district} t={t} lang={lang} />
              </div>
              <section className="panel steps">
                <header className="card-head">
                  <h2>{t("How planning works")}</h2>
                </header>
                <ol className="step-list">
                  {[
                    [
                      "Describe your farm",
                      "Land, soil, water, sowing date and budget.",
                    ],
                    [
                      "Compare five crops",
                      "Harvest-price forecast from AGMARKNET history, district yield and cost per acre.",
                    ],
                    [
                      "Check the downside",
                      "Risk score, low-price scenario and a land split that fits your budget and water.",
                    ],
                  ].map(([title, body], i) => (
                    <li key={title}>
                      <span className="step-number">{i + 1}</span>
                      <div>
                        <h3>{t(title)}</h3>
                        <p className="muted">{t(body)}</p>
                      </div>
                    </li>
                  ))}
                </ol>
                <div className="quick-start">
                  <span className="muted">
                    {t("Or start from an example:")}
                  </span>
                  {sampleLabels.map((label, i) => (
                    <button
                      className="link-chip"
                      key={label}
                      disabled={busy}
                      onClick={() => analyze(samples[i])}
                    >
                      {t(label)}
                    </button>
                  ))}
                </div>
              </section>
            </>
          )}
          {page === "planner" && (
            <Planner
              {...{ profile, setProfile, districts, t, busy }}
              planChanged={planChanged}
              onSubmit={() => analyze()}
              onSample={(p) => setProfile(p)}
            />
          )}
          {protectedPage && !plan && (
            <div className="empty panel">
              <Sprout size={42} />
              <h2>{t("Create a farm plan to use this tool.")}</h2>
              <button className="primary" onClick={() => go("planner")}>
                {t("Open planner")}
                <ArrowRight size={18} />
              </button>
            </div>
          )}
          {plan && protectedPage && (
            <>
              {planChanged && (
                <div className="message plan-update" role="status">
                  <span>
                    {t(
                      "Farm details changed. Update the plan to see new results.",
                    )}
                  </span>
                  <button
                    className="primary"
                    disabled={busy}
                    onClick={() => analyze()}
                  >
                    {busy ? t("Loading…") : t("Analyze my farm")}
                  </button>
                </div>
              )}
              <div className="page-heading">
                <div>
                  <p className="eyebrow">
                    {plan.profile.district} · {number(plan.profile.acres)}{" "}
                    {t("Acres")} · {t(plan.profile.season)}
                  </p>
                  <h1>
                    {t(
                      navigation.find((n) => n[0] === page)?.[1] ||
                        "Recommendations",
                    )}
                  </h1>
                </div>
                <div className="actions">
                  <button className="secondary" onClick={() => go("planner")}>
                    {t("Edit farm")}
                  </button>
                  <button
                    className="primary"
                    onClick={save}
                    disabled={planChanged || busy}
                  >
                    <Save size={17} />
                    {t("Save this plan")}
                  </button>
                </div>
              </div>
              {page === "dashboard" && (
                <>
                  <div className="stats-grid">
                    <Stat
                      icon={LandPlot}
                      label={t("Land area (acres)")}
                      value={number(plan.profile.acres)}
                    />
                    <Stat
                      icon={Wallet}
                      label={t("Cultivation budget (₹)")}
                      value={currency(plan.profile.budget)}
                    />
                    <Stat
                      icon={Droplets}
                      label={t("Water availability")}
                      value={t(plan.profile.water)}
                    />
                    <Stat
                      icon={ShieldCheck}
                      label={t("Risk tolerance")}
                      value={t(plan.profile.risk)}
                    />
                  </div>
                  <div className="section-title">
                    <h2>
                      {t("Recommendations")}{" "}
                      <span className="muted count">
                        {plan.recommendations.length}
                      </span>
                    </h2>
                    <button
                      className="text-button"
                      onClick={() => go("compare")}
                    >
                      {t("Compare crops")} <ArrowRight size={17} />
                    </button>
                  </div>
                  {plan.provenance === "observed" && (
                    <p className="recommend-note">
                      <Database size={15} />
                      {t(
                        "Historical prices · Published crop-credit benchmarks or your edited costs",
                      )}
                    </p>
                  )}
                  {plan.recommendations.length ? (
                    <div className="recommend-grid">
                      {plan.recommendations.map((c, i) => (
                        <CropCard
                          key={c.crop}
                          {...{ c, t, name }}
                          index={i}
                          onClick={() => {
                            setSelected(c.crop);
                            go("profit");
                          }}
                        />
                      ))}
                    </div>
                  ) : (
                    <NoRecommendations
                      plan={plan}
                      t={t}
                      name={name}
                      onEdit={() => go("planner")}
                      onCrop={(crop) => {
                        setSelected(crop);
                        go("profit");
                      }}
                      onAllocate={() => go("allocation")}
                    />
                  )}
                  <AdditionalCrops plan={plan} lang={lang} t={t} />
                  <div className="two-col">
                    <ProfitChart plan={plan} t={t} name={name} />
                    <Weather
                      district={plan.profile.district}
                      t={t}
                      lang={lang}
                    />
                  </div>
                  <div className="disclaimer">
                    <ShieldCheck size={19} />
                    {t("No future profit is guaranteed.")}
                  </div>
                </>
              )}
              {page === "compare" && (
                <section className="panel">
                  <div className="table-scroll">
                    <table>
                      <thead>
                        <tr>
                          {[
                            "Crop",
                            "Suitability",
                            "Price / quintal",
                            "Yield / acre",
                            "Cost",
                            "Revenue",
                            "Net profit",
                            "Risk",
                            "Data quality",
                          ].map((k) => (
                            <th key={k}>{t(k)}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {plan.crops.map((c) => (
                          <tr key={c.crop}>
                            <td>
                              <button
                                className="text-button"
                                onClick={() => {
                                  setSelected(c.crop);
                                  go("profit");
                                }}
                              >
                                {name(c)}
                              </button>
                              <small>
                                {c.score === null
                                  ? c.suitability.eligible
                                    ? c.affordable
                                      ? t(
                                          c.forecast.price !== null &&
                                            !c.finance
                                            ? "Yield verification required"
                                            : "Forecast unavailable",
                                        )
                                      : t("Over budget")
                                    : t("Not eligible")
                                  : `${c.score}/100`}
                              </small>
                            </td>
                            <td>{c.suitability.score}/100</td>
                            <td>{currency(c.forecast.price)}</td>
                            <td>{number(c.yield.expected)} q</td>
                            <td>
                              {currency(
                                c.finance?.expected.cost ??
                                  c.cost_per_acre * plan.profile.acres,
                              )}
                            </td>
                            <td>{currency(c.finance?.expected.revenue)}</td>
                            <td>{currency(c.finance?.expected.net_profit)}</td>
                            <td>
                              <RiskBadge c={c} t={t} />
                            </td>
                            <td>
                              {t(forecastLabel(c))}
                              {c.forecast.price_scope && (
                                <small>{c.forecast.price_scope}</small>
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <RiskComparison plan={plan} t={t} name={name} />
                  <div className="two-col details-list">
                    {plan.crops.map((c) => (
                      <div key={c.crop}>
                        <h3>{name(c)}</h3>
                        {c.suitability.warnings.map((w) => (
                          <p className="muted" key={w}>
                            • {t(w)}
                          </p>
                        ))}
                        {c.forecast.warning && (
                          <p className="muted">{t(c.forecast.warning ?? "")}</p>
                        )}
                      </div>
                    ))}
                  </div>
                </section>
              )}
              {["market", "profit", "scenario"].includes(page) && current && (
                <>
                  <div className="selector-row">
                    <label>
                      {t("Selected crop")}
                      <select
                        value={current.crop}
                        onChange={(e) => setSelected(e.target.value)}
                      >
                        {plan.crops.map((c) => (
                          <option key={c.crop} value={c.crop}>
                            {name(c)}
                          </option>
                        ))}
                      </select>
                    </label>
                  </div>
                  {page === "market" && <MarketChart c={current} t={t} />}
                  {page === "profit" && (
                    <ProfitDetails
                      key={current.crop}
                      c={current}
                      t={t}
                      profile={plan.profile}
                      update={(p) => analyze(p)}
                    />
                  )}
                  {page === "scenario" && (
                    <Scenario
                      key={current.crop}
                      c={current}
                      profile={plan.profile}
                      t={t}
                    />
                  )}
                </>
              )}
              {page === "allocation" && (
                <AllocationView
                  key={JSON.stringify(plan.profile)}
                  plan={plan}
                  t={t}
                  cropName={cropName}
                />
              )}
            </>
          )}
          {page === "assistant" && (
            <>
              <div className="page-heading">
                <div>
                  <h1>{t("AI assistant")}</h1>
                  <p className="muted">
                    {plan
                      ? `${plan.profile.district} · ${number(plan.profile.acres)} ${t("Acres")}`
                      : t(
                          "Ask a farming question or create a plan for personalized estimates.",
                        )}
                  </p>
                </div>
                <button className="secondary" onClick={() => go("planner")}>
                  {t(plan ? "Edit farm" : "Start planning")}
                </button>
              </div>
              <AssistantView
                key={plan ? JSON.stringify(plan.profile) : "general"}
                plan={plan}
                t={t}
                lang={lang}
              />
            </>
          )}
          {page === "saved" && (
            <SavedView
              t={t}
              onOpen={(p) => {
                setPlan(p);
                setProfile(p.profile);
                setSelected(
                  p.recommendations[0]?.crop || p.crops[0]?.crop || "maize",
                );
                go("dashboard");
              }}
            />
          )}
          {page === "data" && <DataView t={t} />}
        </div>
        <footer>
          AgriPlan AI · Telangana{" "}
          <span>{t("Market and yield estimates are uncertain.")}</span>
        </footer>
      </main>
    </div>
  );
}

type T = (text: string) => string;
function AdditionalCrops({ plan, lang, t }: { plan: Plan; lang: Lang; t: T }) {
  const options = plan.additional_crops;
  if (!options?.length) return null;
  const matches = options.filter((crop) => crop.matches);
  const row = (crop: (typeof options)[number]) => (
    <li key={crop.name}>
      <strong>{lang === "te" ? crop.te : crop.name}</strong>
      {" · "}
      {crop.seasons.map(t).join(", ")}
      {" · "}
      {crop.soils.map(t).join(", ")}
      {crop.needs_assured_irrigation && <> · {t("Assured irrigation")}</>}
    </li>
  );
  return (
    <section className="panel additional-crops" aria-labelledby="additional-crops-title">
      <h2 id="additional-crops-title">{t("More crops to consider")}</h2>
      <p className="muted">
        {t(
          "Screened for soil, sowing season and irrigation. Harvest-price and profit estimates are unavailable for these crops.",
        )}
      </p>
      {matches.length ? (
        <ul>{matches.map(row)}</ul>
      ) : (
        <p>{t("No additional crop matched the selected conditions.")}</p>
      )}
      <details>
        <summary>{t("Browse all additional crops")}</summary>
        <ul>{options.map(row)}</ul>
      </details>
    </section>
  );
}
function Planner({
  profile,
  setProfile,
  districts,
  t,
  busy,
  planChanged,
  onSubmit,
  onSample,
}: {
  profile: Profile;
  setProfile: React.Dispatch<React.SetStateAction<Profile>>;
  districts: District[];
  t: T;
  busy: boolean;
  planChanged: boolean;
  onSubmit: () => void;
  onSample: (p: Profile) => void;
}) {
  const update = (k: keyof Profile, v: unknown) =>
    setProfile((p) => ({ ...p, [k]: v }));
  const select = (key: keyof Profile, label: string, values: string[]) => (
    <label>
      {t(label)}
      <select
        value={String(profile[key])}
        disabled={busy}
        onChange={(e) => {
          const value = e.target.value;
          if (key === "season") {
            const season = value as Profile["season"];
            setProfile((p) => ({
              ...p,
              season,
              sowing_date:
                seasonForDate(p.sowing_date) === season
                  ? p.sowing_date
                  : nextSeasonDate(season),
            }));
          } else update(key, value);
        }}
      >
        {values.map((v) => (
          <option key={v} value={v}>
            {t(v)}
          </option>
        ))}
      </select>
    </label>
  );
  const input = (
    key: keyof Profile,
    label: string,
    type = "text",
    min?: number,
  ) => (
    <label>
      {t(label)}
      <input
        required={type !== "text"}
        type={type}
        min={min}
        step={type === "number" ? "any" : undefined}
        disabled={busy}
        value={String(profile[key] ?? "")}
        onChange={(e) => {
          const value = e.target.value;
          if (key === "sowing_date") {
            setProfile((p) => ({
              ...p,
              sowing_date: value,
              season: seasonForDate(value) || p.season,
            }));
          } else update(key, type === "number" ? Number(value) : value);
        }}
      />
    </label>
  );
  const districtOptions = [...new Set(districts.map((d) => d.name))];
  const marketOptions = districts
    .filter((d) => d.name === profile.district)
    .map((d) => d.market);
  return (
    <>
      <div className="page-heading">
        <div>
          <p className="eyebrow">{t("Farm details")}</p>
          <h1>{t("Plan crops")}</h1>
          <p className="muted">
            {t("Start with your land, water and budget.")}
          </p>
          {planChanged && (
            <p className="form-note" role="status">
              {t(
                "Farm details changed. Analyze again to refresh your results.",
              )}
            </p>
          )}
        </div>
      </div>
      <div className="planner-layout">
        <form
          className="form-stack"
          onSubmit={(e) => {
            e.preventDefault();
            onSubmit();
          }}
        >
          <section className="panel">
            <div className="panel-heading">
              <LandPlot size={23} />
              <h2>{t("Farm details")}</h2>
            </div>
            <div className="form-grid">
              <label>
                {t("District")}
                <select
                  value={profile.district}
                  disabled={busy}
                  onChange={(e) =>
                    setProfile((p) => ({
                      ...p,
                      district: e.target.value,
                      market: defaultMarket(e.target.value, districts),
                    }))
                  }
                >
                  {(districtOptions.length
                    ? districtOptions
                    : [profile.district]
                  ).map((d) => (
                    <option key={d}>{d}</option>
                  ))}
                </select>
              </label>
              <label>
                {t("Market")}
                <select
                  value={profile.market}
                  disabled={busy}
                  onChange={(e) => update("market", e.target.value)}
                >
                  {(marketOptions.length
                    ? marketOptions
                    : [profile.market]
                  ).map((m) => (
                    <option key={m}>{m}</option>
                  ))}
                </select>
              </label>
              {input("village", "Village (optional)")}
              {input("acres", "Land area (acres)", "number", 0.01)}
              {input("sowing_date", "Sowing date", "date")}
              {select("season", "Season", ["Kharif", "Rabi"])}
            </div>
            <p className="form-note">
              {t(
                "Kharif: May–August. Rabi: October–January. Changing season adjusts an incompatible sowing date.",
              )}
            </p>
            {profile.sowing_date && !seasonForDate(profile.sowing_date) && (
              <p className="form-note" role="status">
                <AlertTriangle size={16} />
                {t(
                  "This sowing month is outside the supported season windows. Price estimates may still be available.",
                )}
              </p>
            )}
          </section>
          <section className="panel">
            <div className="panel-heading">
              <Droplets size={23} />
              <h2>{t("Soil and water")}</h2>
            </div>
            <div className="form-grid">
              {select("soil", "Soil type", [
                "Unknown",
                "Loam",
                "Red",
                "Black",
                "Sandy loam",
                "Clay",
              ])}
              {select("irrigation", "Irrigation", [
                "None",
                "Limited",
                "Assured",
              ])}
              {select("water", "Water availability", ["Low", "Medium", "High"])}
              {input("previous_crop", "Previous crop (optional)")}
            </div>
            <details>
              <summary>{t("Optional measurements")} (N/P/K mg/kg)</summary>
              <div className="form-grid">
                {["N", "P", "K"].map((k) => (
                  <label key={k}>
                    {k}
                    <input
                      type="number"
                      min="0"
                      disabled={busy}
                      value={profile.nutrients[k] ?? ""}
                      onChange={(e) => {
                        const nutrients = { ...profile.nutrients };
                        if (e.target.value === "") delete nutrients[k];
                        else nutrients[k] = Number(e.target.value);
                        update("nutrients", nutrients);
                      }}
                    />
                  </label>
                ))}
                {(
                  [
                    [
                      "seasonal_temperature",
                      "Typical seasonal temperature (°C)",
                    ],
                    ["seasonal_rainfall", "Expected seasonal rainfall (mm)"],
                  ] as const
                ).map(([key, label]) => (
                  <label key={key}>
                    {t(label)}
                    <input
                      type="number"
                      step="any"
                      disabled={busy}
                      value={profile[key] ?? ""}
                      onChange={(e) =>
                        update(
                          key,
                          e.target.value === "" ? null : Number(e.target.value),
                        )
                      }
                    />
                  </label>
                ))}
              </div>
            </details>
          </section>
          <section className="panel">
            <div className="panel-heading">
              <Wallet size={23} />
              <h2>{t("Financial preferences")}</h2>
            </div>
            <div className="form-grid">
              {input("budget", "Cultivation budget (₹)", "number", 0)}
              {select("risk", "Risk tolerance", ["Low", "Medium", "High"])}
            </div>
            <p className="form-note">
              <Database size={15} /> {t("Historical AGMARKNET prices")} ·{" "}
              {t("Costs are editable planning assumptions.")}
            </p>
            <p className="form-note">
              {t(
                "Market and sowing date affect the harvest price. Land, soil, water and budget affect crop suitability, profit and ranking.",
              )}
            </p>
            <label>{t("Preferred crops (optional)")}</label>
            <div className="chip-row">
              {cropOptions.map(([id, en, te]) => (
                <button
                  type="button"
                  disabled={busy}
                  className={`chip ${profile.preferred.includes(id) ? "chosen" : ""}`}
                  key={id}
                  onClick={() =>
                    update(
                      "preferred",
                      profile.preferred.includes(id)
                        ? profile.preferred.filter((x) => x !== id)
                        : [...profile.preferred, id],
                    )
                  }
                >
                  {document.documentElement.lang === "te" ? te : en}
                </button>
              ))}
            </div>
          </section>
          <button className="primary submit" type="submit" disabled={busy}>
            {busy ? t("Loading…") : t("Analyze my farm")}
            <ArrowRight size={20} />
          </button>
        </form>
        <aside className="panel side-panel">
          <div className="panel-heading">
            <h2>{t("Example farms")}</h2>
          </div>
          <p className="muted">{t("Fill the form with a typical farm.")}</p>
          {sampleLabels.map((s, i) => (
            <button
              className="sample"
              key={s}
              disabled={busy}
              onClick={() => onSample(samples[i])}
            >
              {t(s)}
              <ChevronRight size={17} />
            </button>
          ))}
          <div className="info-block">
            <ShieldCheck size={24} />
            <p>{t("No future profit is guaranteed.")}</p>
          </div>
        </aside>
      </div>
    </>
  );
}

function Stat({
  icon: Icon,
  label,
  value,
}: {
  icon: typeof Sprout;
  label: string;
  value: string;
}) {
  return (
    <div className="stat">
      <span className="stat-icon">
        <Icon size={21} />
      </span>
      <div>
        <small>{label}</small>
        <strong>{value}</strong>
      </div>
    </div>
  );
}
function RiskBadge({ c, t }: { c: Crop; t: T }) {
  return (
    <span className={`risk-badge risk-${c.risk.level.toLowerCase()}`}>
      <span />
      {t(c.risk.level)}
      {c.risk.score != null ? ` · ${c.risk.score}` : ""}
    </span>
  );
}
function forecastLabel(c: Crop) {
  if (c.forecast.price === null) return "Forecast unavailable";
  if (c.forecast.provenance === "synthetic") return "Synthetic demo data";
  if (c.forecast.estimate_type === "historical_reference")
    return "Historical seasonal estimate";
  return c.forecast.reference_market
    ? "Reference market model forecast"
    : "Observed model forecast";
}

function NoRecommendations({
  plan,
  t,
  name,
  onEdit,
  onCrop,
  onAllocate,
}: {
  plan: Plan;
  t: T;
  name: (c: Crop) => string;
  onEdit: () => void;
  onCrop: (crop: string) => void;
  onAllocate: () => void;
}) {
  return (
    <section className="panel no-recommendations">
      <div className="panel-heading">
        <AlertTriangle size={24} />
        <h3>{t("No crop meets every farm constraint")}</h3>
      </div>
      <p className="muted">
        {t(
          "Available harvest price estimates are shown below. Review the reasons before changing your farm plan.",
        )}
      </p>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              {[
                "Crop",
                "Harvest price / quintal",
                "Full-land cultivation cost",
                "Why it is not recommended",
              ].map((label) => (
                <th key={label}>{t(label)}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {plan.crops.map((c) => (
              <tr key={c.crop}>
                <td>
                  <button
                    className="text-button"
                    onClick={() => onCrop(c.crop)}
                  >
                    {name(c)} <ChevronRight size={16} />
                  </button>
                </td>
                <td>
                  <b>{currency(c.forecast.price)}</b>
                  <small>{t(forecastLabel(c))}</small>
                  {c.forecast.price !== null && (
                    <small>{c.forecast.price_scope}</small>
                  )}
                  {c.forecast.price === null && c.forecast.warning && (
                    <small>{t(c.forecast.warning)}</small>
                  )}
                </td>
                <td>{currency(c.cost_per_acre * plan.profile.acres)}</td>
                <td>
                  {!c.suitability.eligible && (
                    <small>
                      {t("Not eligible")} ·{" "}
                      {c.suitability.warnings
                        .slice(0, -1)
                        .map((w) => t(w))
                        .join(" ")}
                    </small>
                  )}
                  {!c.affordable && (
                    <small>
                      {t("Over budget")} · {t("Additional budget required")}:{" "}
                      {currency(
                        Math.max(
                          0,
                          c.cost_per_acre * plan.profile.acres -
                            plan.profile.budget,
                        ),
                      )}
                    </small>
                  )}
                  {c.forecast.price === null && (
                    <small>{t("Forecast unavailable")}</small>
                  )}
                  {c.forecast.price !== null && !c.finance && (
                    <small>{t("Yield verification required")}</small>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="actions">
        <button className="primary" onClick={onEdit}>
          {t("Edit farm")}
        </button>
        {plan.allocation.items.length > 0 && (
          <button className="secondary" onClick={onAllocate}>
            {t("Explore affordable land allocation")}
          </button>
        )}
      </div>
    </section>
  );
}
function CropCard({
  c,
  index,
  t,
  name,
  onClick,
}: {
  c: Crop;
  index: number;
  t: T;
  name: (c: Crop) => string;
  onClick: () => void;
}) {
  return (
    <article className={`crop-card ${index === 0 ? "top-crop" : ""}`}>
      <div className="crop-card-head">
        <span
          className="crop-symbol"
          style={{
            background: cropColor(c.crop) + "22",
            color: cropColor(c.crop),
          }}
        >
          <Leaf size={25} />
        </span>
        <div>
          <h3>{name(c)}</h3>
          <small>
            {t("Suitability")} {c.suitability.score}/100
          </small>
        </div>
        <span className="rank">#{index + 1}</span>
      </div>
      <div className="crop-profit">
        <small>{t("Estimated net profit")}</small>
        <strong>{currency(c.finance?.expected.net_profit)}</strong>
      </div>
      <div className="crop-metrics">
        <div>
          <small>{t("Price / quintal")}</small>
          <b>{currency(c.forecast.price)}</b>
        </div>
        <div>
          <small>{t("Yield / acre")}</small>
          <b>{number(c.yield.expected)} q</b>
        </div>
        <div>
          <small>{t("Cost")}</small>
          <b>{currency(c.finance?.expected.cost)}</b>
        </div>
        <div>
          <small>{t("Expected harvest")}</small>
          <b>{c.forecast.harvest_date}</b>
        </div>
      </div>
      <p className="crop-source">
        {t(forecastLabel(c))}
        {c.forecast.price_scope && ` · ${c.forecast.price_scope}`}
        {c.forecast.as_of && ` · ${c.forecast.as_of.slice(0, 7)}`}
      </p>
      <div className="crop-footer">
        <RiskBadge c={c} t={t} />
        <button className="text-button" onClick={onClick}>
          {t("Profit & risk")}
          <ChevronRight size={17} />
        </button>
      </div>
    </article>
  );
}
const chartProps = { margin: { top: 12, right: 12, left: 4, bottom: 10 } };
function ProfitChart({
  plan,
  t,
  name,
}: {
  plan: Plan;
  t: T;
  name: (c: Crop) => string;
}) {
  const data = plan.recommendations.map((c) => ({
    name: name(c).replace(/ \(.*\)/, ""),
    profit: c.finance!.expected.net_profit,
  }));
  return (
    <section className="panel chart-panel">
      <h2>{t("Profit comparison")}</h2>
      {data.length ? (
        <ResponsiveContainer width="100%" height={230}>
          <BarChart
            layout="vertical"
            data={data}
            margin={{ top: 8, right: 20, left: 0, bottom: 8 }}
          >
            <CartesianGrid
              strokeDasharray="3 3"
              horizontal={false}
              stroke="#e7ece6"
            />
            <YAxis
              type="category"
              dataKey="name"
              tick={{ fontSize: 12 }}
              width={85}
            />
            <XAxis
              type="number"
              tickFormatter={(v) => `${Math.round(v / 1000)}k`}
              tick={{ fontSize: 11 }}
            />
            <Tooltip formatter={(v) => currency(Number(v))} />
            <Bar
              isAnimationActive={false}
              dataKey="profit"
              fill="#3f825c"
              radius={[0, 5, 5, 0]}
              name={t("Net profit")}
            />
          </BarChart>
        </ResponsiveContainer>
      ) : (
        <p className="muted">{t("No data")}</p>
      )}
    </section>
  );
}
function RiskComparison({
  plan,
  t,
  name,
}: {
  plan: Plan;
  t: T;
  name: (c: Crop) => string;
}) {
  const data = plan.crops
    .filter((c) => c.risk.score !== null)
    .map((c) => ({
      name: name(c).replace(/ \(.*\)/, ""),
      risk: c.risk.score,
      level: c.risk.level,
    }));
  return (
    <section className="chart-panel">
      <h2>{t("Risk comparison")}</h2>
      {data.length ? (
        <ResponsiveContainer width="100%" height={250}>
          <BarChart layout="vertical" data={data}>
            <CartesianGrid horizontal={false} strokeDasharray="3 3" />
            <YAxis
              type="category"
              dataKey="name"
              width={100}
              tick={{ fontSize: 12 }}
            />
            <XAxis type="number" domain={[0, 100]} />
            <Tooltip />
            <Bar
              isAnimationActive={false}
              dataKey="risk"
              name={t("Risk score")}
              radius={[0, 4, 4, 0]}
            >
              {data.map((c) => (
                <Cell
                  key={c.name}
                  fill={
                    c.level === "High"
                      ? "#b55d4a"
                      : c.level === "Medium"
                        ? "#c39453"
                        : "#4b825b"
                  }
                />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      ) : (
        <p className="muted">{t("No data")}</p>
      )}
    </section>
  );
}
function MarketChart({ c, t }: { c: Crop; t: T }) {
  const data = [
    ...c.forecast.history.map((p, i) => ({
      date: p.date,
      timestamp: Date.parse(p.date),
      history: p.price as number | null,
      forecast:
        c.forecast.price !== null && i === c.forecast.history.length - 1
          ? p.price
          : null,
      band:
        c.forecast.price !== null && i === c.forecast.history.length - 1
          ? ([p.price, p.price] as [number, number])
          : null,
    })),
    ...(c.forecast.price !== null
      ? [
          {
            date: c.forecast.harvest_date,
            timestamp: Date.parse(c.forecast.harvest_date),
            history: null,
            forecast: c.forecast.price,
            band: [c.forecast.lower!, c.forecast.upper!] as [number, number],
          },
        ]
      : []),
  ];
  return (
    <section className="panel chart-panel">
      <h2>
        {t(
          c.forecast.estimate_type === "historical_reference"
            ? "Historical price and harvest estimate"
            : "Historical price and harvest forecast",
        )}
      </h2>
      <p className="muted">
        {c.forecast.model || t("Forecast unavailable")} ·{" "}
        {t(
          c.forecast.provenance === "synthetic"
            ? "Synthetic demo data"
            : "Observed data",
        )}
        {c.forecast.as_of && ` · ${t("Last observation")} ${c.forecast.as_of}`}
        {c.forecast.price_scope && ` · ${c.forecast.price_scope}`}
      </p>
      <div className="stats-grid compact">
        <Stat
          icon={TrendingUp}
          label={t(
            c.forecast.estimate_type === "historical_reference"
              ? "Seasonal estimate"
              : "Forecast",
          )}
          value={currency(c.forecast.price)}
        />
        <Stat
          icon={CalendarDays}
          label={t("Expected harvest")}
          value={c.forecast.harvest_date}
        />
        <Stat
          icon={ShieldCheck}
          label={t("Price range")}
          value={`${currency(c.forecast.lower)} – ${currency(c.forecast.upper)}`}
        />
      </div>
      {data.length ? (
        <ResponsiveContainer width="100%" height={350}>
          <AreaChart data={data} {...chartProps}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} />
            <XAxis
              dataKey="timestamp"
              type="number"
              scale="time"
              domain={["dataMin", "dataMax"]}
              tickFormatter={(v) => new Date(v).toISOString().slice(0, 7)}
              tick={{ fontSize: 11 }}
              minTickGap={35}
            />
            <YAxis tickFormatter={(v) => `₹${v}`} tick={{ fontSize: 11 }} />
            <Tooltip
              labelFormatter={(v) =>
                new Date(Number(v)).toISOString().slice(0, 10)
              }
            />
            <Legend />
            <Area
              isAnimationActive={false}
              type="monotone"
              dataKey="history"
              stroke="#276947"
              fill="#dcebdd"
              name={t("Historical price")}
            />
            <Area
              isAnimationActive={false}
              type="monotone"
              dataKey="forecast"
              stroke="#b88036"
              fill="none"
              strokeDasharray="5 4"
              dot={{ r: 5 }}
              name={t("Forecast")}
            />
            <Area
              isAnimationActive={false}
              dataKey="band"
              stroke="#c79454"
              fill="#f3dab3"
              name={`${t("Lower estimate")} / ${t("Upper estimate")}`}
              dot={{ r: 5 }}
            />
          </AreaChart>
        </ResponsiveContainer>
      ) : (
        <p>{t("No data")}</p>
      )}
      {c.forecast.warning && (
        <div className="disclaimer">
          <AlertTriangle size={18} />
          {t(c.forecast.warning)}
        </div>
      )}
    </section>
  );
}
function Weather({
  district,
  t,
  lang,
}: {
  district: string;
  t: T;
  lang: Lang;
}) {
  return (
    <WeatherCard district={district} t={t} lang={lang}>
      <WeatherHistory district={district} t={t} />
    </WeatherCard>
  );
}

function WeatherHistory({ district, t }: { district: string; t: T }) {
  const [data, setData] = useState<{
      available: boolean;
      year?: number;
      months?: {
        month: string;
        temperature: number;
        rainfall: number;
        days: number;
      }[];
      warning: string;
    } | null>(null),
    [busy, setBusy] = useState(false);
  const load = () => {
    setBusy(true);
    api<NonNullable<typeof data>>(
      "/weather/" + encodeURIComponent(district) + "/history",
    )
      .then(setData)
      .catch(() =>
        setData({
          available: false,
          warning: "Historical weather unavailable.",
        }),
      )
      .finally(() => setBusy(false));
  };
  return (
    <div className="weather-history">
      <button className="text-button" onClick={load} disabled={busy}>
        {busy ? t("Loading…") : t("Historical weather")}
        <ChevronRight size={16} />
      </button>
      {data?.available && (
        <>
          <h3>
            {t("Rainfall")} · {data.year}
          </h3>
          <ResponsiveContainer width="100%" height={180}>
            <BarChart data={data.months}>
              <XAxis
                dataKey="month"
                tickFormatter={(v) => String(v).slice(5)}
                tick={{ fontSize: 10 }}
              />
              <YAxis tick={{ fontSize: 10 }} />
              <Tooltip />
              <Bar
                isAnimationActive={false}
                dataKey="rainfall"
                name={t("Rainfall") + " (mm)"}
                fill="#81a88e"
              />
            </BarChart>
          </ResponsiveContainer>
        </>
      )}
      {data && <small className="muted">{t(data.warning)}</small>}
    </div>
  );
}
function ProfitDetails({
  c,
  t,
  profile,
  update,
}: {
  c: Crop;
  t: T;
  profile: Profile;
  update: (p: Profile) => void;
}) {
  const [cost, setCost] = useState(c.cost_per_acre),
    [yieldValue, setYield] = useState(
      profile.yield_overrides?.[c.crop]?.toString() || "",
    );
  const f = c.finance?.expected;
  const breakdown = Object.entries(c.cost_breakdown).map(([name, value]) => ({
    name: t(name),
    value,
  }));
  const risk = Object.entries(c.risk.factors).map(([name, value]) => ({
    name: name.replace("_", " "),
    value,
  }));
  return (
    <>
      <div className="stats-grid">
        <Stat
          icon={Wallet}
          label={t("Estimated net profit")}
          value={currency(f?.net_profit)}
        />
        <Stat
          icon={TrendingUp}
          label={t("ROI")}
          value={f?.roi == null ? "—" : `${number(f.roi)}%`}
        />
        <Stat
          icon={ShieldCheck}
          label={t("Break-even price")}
          value={currency(f?.break_even)}
        />
        <Stat
          icon={LandPlot}
          label={t("Total yield")}
          value={`${number(f?.total_yield)} q`}
        />
      </div>
      <div className="two-col">
        <section className="panel">
          <h2>{t("Why this crop")}</h2>
          <div className="score-line">
            <div className="score-track">
              <span style={{ width: c.suitability.score + "%" }} />
            </div>
            <b>{c.suitability.score}/100</b>
          </div>
          {c.suitability.reasons.map((reason) => (
            <p className="line-item" key={reason}>
              <CheckCircle2 size={17} />
              {t(reason)}
            </p>
          ))}
          <h3>{t("Warnings")}</h3>
          {c.suitability.warnings.map((w) => (
            <p className="line-item muted" key={w}>
              <AlertTriangle size={16} />
              {t(w)}
            </p>
          ))}
          <p className="muted">
            {t("Water needs")}{" "}
            {t(["", "Low", "Medium", "High"][c.suitability.water])} ·{" "}
            {c.suitability.temperature.join("–")}°C ·{" "}
            {t("Indicative crop water need")} {c.suitability.rainfall.join("–")}{" "}
            mm
          </p>
          {c.suitability.climate && (
            <p className="muted">
              {t("Historical seasonal context")} ({c.suitability.climate.period}
              ): {number(c.suitability.climate.temperature)}°C ·{" "}
              {number(c.suitability.climate.rainfall)} mm · Open-Meteo
            </p>
          )}
          <p className="muted">{t(c.forecast.warning ?? "")}</p>
        </section>
        <section className="panel">
          <h2>{t("Input assumptions")}</h2>
          <p className="muted">
            {t(c.yield.method)}. {t(c.yield.warning)}
          </p>
          <p className="muted">{t(c.cost_source)}</p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              update({
                ...profile,
                cost_overrides: { ...profile.cost_overrides, [c.crop]: cost },
                yield_overrides: yieldValue.trim()
                  ? { ...profile.yield_overrides, [c.crop]: Number(yieldValue) }
                  : Object.fromEntries(
                      Object.entries(profile.yield_overrides || {}).filter(
                        ([key]) => key !== c.crop,
                      ),
                    ),
              });
            }}
          >
            <div className="form-grid">
              <label>
                {t("Cost per acre")}
                <input
                  type="number"
                  required
                  min="0"
                  step="any"
                  value={cost}
                  onChange={(e) => setCost(Number(e.target.value))}
                />
              </label>
              <label>
                {t("Yield override")} (q/acre)
                <input
                  type="number"
                  min="0"
                  step="any"
                  value={yieldValue}
                  placeholder={
                    c.crop === "chilli" && profile.mode === "observed"
                      ? t("Enter verified dry chilli yield")
                      : `${c.yield.expected}`
                  }
                  onChange={(e) => setYield(e.target.value)}
                />
              </label>
            </div>
            <button className="primary" type="submit">
              {t("Recalculate")}
            </button>
          </form>
        </section>
      </div>
      <div className="two-col">
        <section className="panel chart-panel">
          <h2>{t("Cultivation costs")}</h2>
          <p className="muted">
            {t(
              "Illustrative expense allocation of the editable total; component costs are not individually sourced.",
            )}
          </p>
          <ResponsiveContainer width="100%" height={280}>
            <BarChart
              layout="vertical"
              data={breakdown}
              margin={{ left: 22, right: 20 }}
            >
              <XAxis
                type="number"
                tickFormatter={(v) => `${Math.round(v / 1000)}k`}
              />
              <YAxis
                type="category"
                dataKey="name"
                width={92}
                tick={{ fontSize: 12 }}
              />
              <Tooltip formatter={(v) => currency(Number(v))} />
              <Bar
                isAnimationActive={false}
                dataKey="value"
                fill="#7ea67f"
                radius={[0, 4, 4, 0]}
              />
            </BarChart>
          </ResponsiveContainer>
        </section>
        <section className="panel chart-panel">
          <div className="section-title">
            <h2>{t("Risk factors")}</h2>
            <RiskBadge c={c} t={t} />
          </div>
          <ResponsiveContainer width="100%" height={280}>
            <BarChart
              layout="vertical"
              data={risk}
              margin={{ left: 25, right: 20 }}
            >
              <XAxis type="number" />
              <YAxis
                dataKey="name"
                type="category"
                width={104}
                tick={{ fontSize: 11 }}
              />
              <Tooltip />
              <Bar
                isAnimationActive={false}
                dataKey="value"
                fill="#bd925d"
                radius={[0, 4, 4, 0]}
              />
            </BarChart>
          </ResponsiveContainer>
          <p className="muted">
            {c.risk.method}. {c.risk.warning}
          </p>
        </section>
      </div>
      {c.finance && (
        <section className="panel">
          <h2>{t("Profit range")}</h2>
          <div className="three-col">
            {(["pessimistic", "expected", "optimistic"] as const).map((k) => (
              <div className="scenario-tile" key={k}>
                <small>{t(k[0].toUpperCase() + k.slice(1))}</small>
                <strong>{currency(c.finance![k].net_profit)}</strong>
                <span>
                  {t("Potential loss")} {currency(c.finance![k].loss)}
                </span>
              </div>
            ))}
          </div>
        </section>
      )}
    </>
  );
}
function AllocationView({
  plan,
  t,
  cropName,
}: {
  plan: Plan;
  t: T;
  cropName: (id: string) => string;
}) {
  const a = plan.allocation;
  const [items, setItems] = useState(
    plan.crops
      .filter((c) => c.suitability.eligible && c.finance)
      .map((c) => ({
        crop: c.crop,
        acres: a.items.find((i) => i.crop === c.crop)?.acres || 0,
      })),
  );
  const [result, setResult] = useState<{
      feasible: boolean;
      acres: number;
      cost: number;
      net_profit: number;
      water_units: number;
    } | null>(null),
    [error, setError] = useState("");
  const chart = [
    ...a.items.map((x) => ({
      name: cropName(x.crop),
      value: x.acres,
      color: cropColor(x.crop),
    })),
    ...(a.fallow_acres
      ? [{ name: t("Fallow"), value: a.fallow_acres, color: "#e2e5d9" }]
      : []),
  ];
  const check = async () => {
    setError("");
    try {
      setResult(
        await api("/allocation/custom", { profile: plan.profile, items }),
      );
    } catch (e) {
      setError((e as Error).message);
    }
  };
  return (
    <>
      <div className="stats-grid">
        <Stat icon={Wallet} label={t("Budget used")} value={currency(a.cost)} />
        <Stat
          icon={TrendingUp}
          label={t("Estimated net profit")}
          value={currency(a.net_profit)}
        />
        <Stat
          icon={LandPlot}
          label={t("Fallow")}
          value={`${number(a.fallow_acres)} ${t("Acres")}`}
        />
        <Stat
          icon={Droplets}
          label={t("Water units")}
          value={number(a.water_units)}
        />
      </div>
      <div className="two-col">
        <section className="panel chart-panel">
          <h2>{t("Suggested allocation")}</h2>
          <ResponsiveContainer width="100%" height={280}>
            <PieChart>
              <Pie
                isAnimationActive={false}
                data={chart}
                dataKey="value"
                nameKey="name"
                innerRadius={65}
                outerRadius={100}
                paddingAngle={3}
                label
              >
                {chart.map((c) => (
                  <Cell key={c.name} fill={c.color} />
                ))}
              </Pie>
              <Tooltip />
              <Legend />
            </PieChart>
          </ResponsiveContainer>
          <p className="muted">{a.method}</p>
        </section>
        <section className="panel chart-panel">
          <h2>{t("Profit comparison")}</h2>
          <ResponsiveContainer width="100%" height={280}>
            <BarChart
              data={[
                {
                  name: t("Single crop"),
                  profit: a.single_crop?.net_profit ?? null,
                },
                { name: t("Diversified"), profit: a.net_profit },
              ]}
            >
              <CartesianGrid strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="name" />
              <YAxis tickFormatter={(v) => `${Math.round(v / 1000)}k`} />
              <Tooltip formatter={(v) => currency(Number(v))} />
              <Bar
                isAnimationActive={false}
                dataKey="profit"
                fill="#478563"
                radius={[6, 6, 0, 0]}
              />
            </BarChart>
          </ResponsiveContainer>
          {a.single_crop && (
            <p className="muted">
              {t("Single crop")}: {cropName(a.single_crop.crop)}
            </p>
          )}
        </section>
      </div>
      <section className="panel">
        <h2>{t("Customize allocation")}</h2>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            check();
          }}
        >
          <div className="form-grid">
            {items.map((item, i) => (
              <label key={item.crop}>
                {cropName(item.crop)} ({t("Acres")})
                <input
                  type="number"
                  required
                  min="0"
                  step="any"
                  value={item.acres}
                  onChange={(e) => {
                    setItems((old) =>
                      old.map((x, j) =>
                        i === j ? { ...x, acres: Number(e.target.value) } : x,
                      ),
                    );
                    setResult(null);
                  }}
                />
              </label>
            ))}
          </div>
          <button className="primary" type="submit">
            {t("Check allocation")}
          </button>
        </form>
        {error && <p className="message error">{error}</p>}
        {result && (
          <div className={`message ${result.feasible ? "success" : "error"}`}>
            {result.feasible ? t("Feasible") : t("Constraints exceeded")} ·{" "}
            {number(result.acres)} {t("Acres")} · {currency(result.cost)} ·{" "}
            {t("Net profit")} {currency(result.net_profit)}
          </div>
        )}
      </section>
    </>
  );
}

function Scenario({ c, profile, t }: { c: Crop; profile: Profile; t: T }) {
  const initial = {
    price: c.forecast.price ?? 0,
    yield_per_acre: c.yield.expected,
    cost_per_acre: c.cost_per_acre,
    acres: profile.acres,
  };
  const [values, setValues] = useState(initial),
    [budget, setBudget] = useState(profile.budget),
    [result, setResult] = useState<Finance | null>(null),
    [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    const timer = setTimeout(() => {
      api<Finance>("/scenario", values)
        .then((r) => {
          if (active) {
            setResult(r);
            setError("");
          }
        })
        .catch((e) => {
          if (active) setError(e.message);
        });
    }, 180);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [values]);
  const entries = Object.entries({
    price: "Market price (₹/q)",
    yield_per_acre: "Expected yield (q/acre)",
    cost_per_acre: "Cost (₹/acre)",
    acres: "Land area (acres)",
  });
  return (
    <>
      <div className="two-col">
        <section className="panel">
          <h2>{t("What-if simulator")}</h2>
          {c.forecast.price === null && (
            <p className="message error">
              {t("Forecast unavailable")} · Enter your own price.
            </p>
          )}
          <div className="form-grid">
            {entries.map(([k, label]) => (
              <label key={k}>
                {t(label)}
                <input
                  type="number"
                  min="0"
                  step="any"
                  value={values[k as keyof typeof values]}
                  onChange={(e) =>
                    setValues((v) => ({
                      ...v,
                      [k]: Math.max(0, Number(e.target.value)),
                    }))
                  }
                />
              </label>
            ))}
            <label>
              {t("Budget (₹)")}
              <input
                min="0"
                type="number"
                value={budget}
                onChange={(e) => setBudget(Math.max(0, Number(e.target.value)))}
              />
            </label>
          </div>
          <div className="chip-row">
            <button
              className="chip"
              onClick={() =>
                setValues({ ...initial, price: initial.price * 0.8 })
              }
            >
              {t("Price −20%")}
            </button>
            <button
              className="chip"
              onClick={() =>
                setValues({
                  ...initial,
                  cost_per_acre: initial.cost_per_acre * 1.15,
                })
              }
            >
              {t("Cost +15%")}
            </button>
            <button
              className="chip"
              onClick={() =>
                setValues({
                  ...initial,
                  yield_per_acre: initial.yield_per_acre * 0.75,
                })
              }
            >
              {t("Yield −25%")}
            </button>
            <button
              className="chip"
              onClick={() => {
                setValues(initial);
                setBudget(profile.budget);
              }}
            >
              {t("Reset")}
            </button>
          </div>
          {error && <p className="message error">{error}</p>}
        </section>
        <section className="panel chart-panel">
          <h2>{t("Profit comparison")}</h2>
          <ResponsiveContainer width="100%" height={270}>
            <BarChart
              data={[
                {
                  name: t("Actual plan"),
                  revenue: c.finance?.expected.revenue,
                  cost: c.finance?.expected.cost,
                  profit: c.finance?.expected.net_profit,
                },
                {
                  name: t("Scenario"),
                  revenue: result?.revenue,
                  cost: result?.cost,
                  profit: result?.net_profit,
                },
              ]}
            >
              <CartesianGrid strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="name" />
              <YAxis tickFormatter={(v) => `${Math.round(v / 1000)}k`} />
              <Tooltip formatter={(v) => currency(Number(v))} />
              <Legend />
              <Bar
                isAnimationActive={false}
                dataKey="revenue"
                name={t("Revenue")}
                fill="#91b49a"
              />
              <Bar
                isAnimationActive={false}
                dataKey="cost"
                name={t("Cost")}
                fill="#d9ad79"
              />
              <Bar
                isAnimationActive={false}
                dataKey="profit"
                name={t("Net profit")}
                fill="#317750"
              />
            </BarChart>
          </ResponsiveContainer>
        </section>
      </div>
      {result && (
        <>
          <div className="stats-grid">
            <Stat
              icon={Wallet}
              label={t("Revenue")}
              value={currency(result.revenue)}
            />
            <Stat
              icon={TrendingUp}
              label={t("Net profit")}
              value={currency(result.net_profit)}
            />
            <Stat
              icon={ShieldCheck}
              label={t("ROI")}
              value={result.roi === null ? "—" : `${number(result.roi)}%`}
            />
            <Stat
              icon={AlertTriangle}
              label={t("Potential loss")}
              value={currency(result.loss)}
            />
          </div>
          <div className="panel">
            <p>
              <b>{t("Break-even price")}</b> {currency(result.break_even)} / q
            </p>
            <p>
              <b>{t("Cost")}</b> {currency(result.cost)} · {t("Budget (₹)")}{" "}
              {currency(budget)}
            </p>
            <p
              className={
                result.cost > budget || values.acres > profile.acres
                  ? "message error"
                  : "message success"
              }
            >
              {result.cost > budget || values.acres > profile.acres
                ? t("Constraints exceeded")
                : t("Feasible")}
            </p>
          </div>
        </>
      )}
    </>
  );
}

function AssistantView({
  plan,
  t,
  lang,
}: {
  plan: Plan | null;
  t: T;
  lang: Lang;
}) {
  return <AssistantChat plan={plan} t={t} lang={lang} />;
}
function SavedView({ t, onOpen }: { t: T; onOpen: (p: Plan) => void }) {
  const [list, setList] = useState<Saved[] | null>(null),
    [error, setError] = useState("");
  useEffect(() => {
    api<Saved[]>("/plans")
      .then(setList)
      .catch((e) => setError(e.message));
  }, []);
  return (
    <>
      <div className="page-heading">
        <h1>{t("Saved plans")}</h1>
      </div>
      {error && <p className="message error">{error}</p>}
      {list === null ? (
        <p>{t("Loading…")}</p>
      ) : list.length === 0 ? (
        <div className="panel empty">
          <Bookmark size={40} />
          <h2>{t("No saved plans yet")}</h2>
        </div>
      ) : (
        <div className="saved-grid">
          {list.map((s) => (
            <article className="panel" key={s.id}>
              <Bookmark className="green" />
              <h2>{s.name}</h2>
              <p className="muted">
                {s.result.profile.district} · {s.result.profile.acres}{" "}
                {t("Acres")} · {s.created_at.slice(0, 10)}
              </p>
              <p>
                {t(
                  s.result.provenance === "synthetic"
                    ? "Synthetic demo data"
                    : "Observed data",
                )}
              </p>
              <button className="secondary" onClick={() => onOpen(s.result)}>
                {t("Open plan")}
                <ArrowRight size={17} />
              </button>
            </article>
          ))}
        </div>
      )}
    </>
  );
}
function DataView({ t }: { t: T }) {
  const [models, setModels] = useState<Model[]>([]),
    [sources, setSources] = useState<Source[]>([]),
    [yieldModel, setYieldModel] = useState<YieldModel | null>(null),
    [error, setError] = useState("");
  useEffect(() => {
    Promise.all([
      api<Model[]>("/models"),
      api<Source[]>("/sources"),
      api<YieldModel | null>("/yield-model"),
    ])
      .then(([m, s, y]) => {
        setModels(m);
        setSources(s);
        setYieldModel(y);
      })
      .catch((e) => setError(e.message));
  }, []);
  return (
    <>
      <div className="page-heading">
        <h1>{t("Data & methods")}</h1>
        <a className="secondary" href="/docs" target="_blank" rel="noreferrer">
          API / Swagger <ArrowUpRight size={17} />
        </a>
      </div>
      {error && <p className="message error">{error}</p>}
      <section className="panel">
        <h2>{t("Model evaluation")}</h2>
        {models
          .filter((m) => m.provenance === "observed")
          .map((m) => (
            <div key={m.provenance}>
              <p className="data-banner">
                {t(
                  m.provenance === "synthetic"
                    ? "Synthetic demo data"
                    : "Observed data",
                )}{" "}
                · {m.selected}
              </p>
              <p>
                {m.interval} · {(m.test_interval_coverage * 100).toFixed(1)}%
                empirical test coverage.
              </p>
              <p className="muted">
                Train/validation/test rows: {m.rows.join(" / ")} ·{" "}
                {Object.values(m.split).join(" / ")}
              </p>
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Model</th>
                      <th>Validation WAPE</th>
                      <th>Test MAE (₹/q)</th>
                      <th>Test RMSE (₹/q)</th>
                      <th>Test WAPE</th>
                    </tr>
                  </thead>
                  <tbody>
                    {m.models.map((r) => (
                      <tr key={r.model}>
                        <td>{r.model}</td>
                        <td>{r.validation.wape}%</td>
                        <td>{currency(r.test.mae)}</td>
                        <td>{currency(r.test.rmse)}</td>
                        <td>{r.test.wape}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ))}
        {yieldModel && (
          <div>
            <p className="data-banner">
              {t("Observed data")} · {t("Yield model")} · {yieldModel.selected}
            </p>
            <p>
              {yieldModel.task}. DES APY district statistics with Open-Meteo
              season weather; selected feature groups:{" "}
              {yieldModel.selected_groups.join(", ") || "none"}.
              {yieldModel.test_interval_coverage !== undefined &&
                ` ${(yieldModel.test_interval_coverage * 100).toFixed(1)}% empirical test interval coverage.`}
            </p>
            <p className="muted">
              Train/validation/test rows: {yieldModel.rows.join(" / ")} · years{" "}
              {Object.values(yieldModel.split)
                .map((y) => y.join("–"))
                .join(" / ")}{" "}
              · {yieldModel.quality_outliers_removed} quality outliers removed
            </p>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>Model</th>
                    <th>Rolling-CV MAPE</th>
                    <th>Test MAPE</th>
                    <th>Test median APE</th>
                  </tr>
                </thead>
                <tbody>
                  {yieldModel.models.map((r) => (
                    <tr key={r.model}>
                      <td>{r.model}</td>
                      <td>{r.validation.mape}%</td>
                      <td>{r.test.mape}%</td>
                      <td>{r.test.median_ape}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
        <p className="muted">
          Suitability is rule-based. Yield scales Telangana state averages by
          observed district-season factors and a trained weather model. Risk is
          weighted heuristic (market volatility 20, uncertainty 20, yield
          variability 15, water 15, investment 15, downside loss 15). Ranking
          weighs suitability, ROI and risk tolerance.
        </p>
      </section>
      <section className="panel">
        <h2>{t("Data sources")}</h2>
        <div className="source-grid">
          {sources.map((s) => (
            <article className="source-card" key={s.name}>
              <h3>
                {s.url ? (
                  <a href={s.url} target="_blank" rel="noreferrer">
                    {s.name} <ArrowUpRight size={15} />
                  </a>
                ) : (
                  s.name
                )}
              </h3>
              <small>
                {s.status} · {s.accessed}
              </small>
              <p>{s.coverage}</p>
              <p className="muted">{s.limitations}</p>
              <small>{s.license}</small>
            </article>
          ))}
        </div>
      </section>
    </>
  );
}

createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
