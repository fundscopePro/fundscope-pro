import { useEffect, useState } from "react";
import {
  ArrowLeft, ChevronLeft, ChevronRight, Clock3,
  Database, RefreshCw, Search, ShieldCheck
} from "lucide-react";

type FundType = "mutual_fund" | "sif";
type Scheme = {
  id: number;
  name: string;
  fund_type: FundType;
  provider_scheme_code: string;
  category: string | null;
  plan: string | null;
  option: string | null;
};
type SchemePage = { items: Scheme[]; total: number; limit: number; offset: number };
type NavPoint = {
  effective_date: string;
  nav: string;
  currency: string;
  quality_state: string;
  quality_reason: string | null;
  source_url: string;
  retrieved_at: string | null;
  published_at: string | null;
  parser_version: string;
  source_archive: {
    sha256: string;
    byte_size: number;
    archived_at: string | null;
    parser_version: string;
  } | null;
};
type SchemeDetail = {
  id: number;
  name: string;
  fund_type: FundType;
  provider_scheme_code: string;
  category: string | null;
  plan: string | null;
  option: string | null;
  source: { provider_code: string | null; provider_name: string | null; authority: string | null };
  identifiers: { type: string; value: string; valid_from: string | null; valid_to: string | null }[];
  metadata_history: { effective_date: string; name: string; plan: string | null; option: string | null; category: string | null }[];
};
type Transparency = {
  nav: {
    latest_effective_date: string | null;
    latest_retrieved_at: string | null;
    quality_state: string;
    quality_reason: string | null;
    freshness_assessment: string;
  };
  coverage: {
    nav_observations: number;
    metadata_snapshots: number;
    identifier_periods: number;
  };
};

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "https://fundscope-pro-api.onrender.com").replace(/\/$/, "");
const PAGE_SIZE = 50;

async function apiGet<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    signal,
    headers: { Accept: "application/json" },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(body?.detail || `API request failed (${response.status})`);
  }
  return response.json() as Promise<T>;
}

function formatTimestamp(value: string | null) {
  if (!value) return "Not available";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });
}

function TrustState({ state }: { state: string }) {
  const label = state.replaceAll("_", " ");
  return <span className={`trust-state trust-${state}`}>{label}</span>;
}

function NavHistoryChart({ points }: { points: NavPoint[] }) {
  const ordered = points
    .filter((point) => Number.isFinite(Number(point.nav)) && Number(point.nav) > 0)
    .slice()
    .reverse();
  if (ordered.length < 2) {
    return <div className="nav-chart-empty">A NAV trend appears after at least two valid dated observations are available.</div>;
  }

  const values = ordered.map((point) => Number(point.nav));
  const minimum = Math.min(...values);
  const maximum = Math.max(...values);
  const range = maximum - minimum || maximum || 1;
  const width = 800;
  const height = 150;
  const coordinates = values.map((value, index) => {
    const x = (index / (values.length - 1)) * width;
    const y = height - (((value - minimum) / range) * (height - 18)) - 9;
    return { x, y };
  });
  const polyline = coordinates.map((point) => `${point.x},${point.y}`).join(" ");
  const first = ordered[0];
  const last = ordered[ordered.length - 1];
  const formatNav = (value: number) => value.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 4 });

  return (
    <section className="nav-history-chart">
      <div className="nav-chart-heading"><div><span className="eyebrow">OBSERVED NAV LEVEL</span><h4>Historical NAV trend</h4></div><span className="muted-meta">NOT TOTAL RETURN</span></div>
      <div className="nav-chart-metrics"><div><small>EARLIEST</small><strong>{formatNav(values[0])}</strong><span>{first.effective_date}</span></div><div><small>LOWEST / HIGHEST</small><strong>{formatNav(minimum)} / {formatNav(maximum)}</strong><span>{ordered.length} observations plotted</span></div><div><small>LATEST</small><strong>{formatNav(values[values.length - 1])}</strong><span>{last.effective_date}</span></div></div>
      <svg className="nav-history-svg" viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`Historical NAV level from ${first.effective_date} to ${last.effective_date}; this is not a total-return chart.`} preserveAspectRatio="none">
        {[0.25, 0.5, 0.75].map((fraction) => <line key={fraction} x1="0" x2={width} y1={height * fraction} y2={height * fraction} className="nav-chart-gridline"/>)}
        <polyline points={polyline} className="nav-chart-line" fill="none" strokeLinecap="round" strokeLinejoin="round"/>
        <circle cx={coordinates[coordinates.length - 1].x} cy={coordinates[coordinates.length - 1].y} r="4" className="nav-chart-last-point"/>
      </svg>
      <div className="nav-chart-dates"><span>{first.effective_date}</span><span>{last.effective_date}</span></div>
      <p>Displays reported NAV levels only. NAV changes do not equal investor total returns when distributions or other adjustments apply. Each observation's quality state and source archive remain listed below.</p>
    </section>
  );
}

export function FundCatalogue({ fundType, enableFilters = false, initialQuery = "" }: { fundType?: FundType; enableFilters?: boolean; initialQuery?: string }) {
  const [query, setQuery] = useState(initialQuery);
  const [filterFundType, setFilterFundType] = useState<FundType | "">("");
  const [category, setCategory] = useState("");
  const [plan, setPlan] = useState("");
  const [option, setOption] = useState("");
  const [page, setPage] = useState(0);
  const [catalogue, setCatalogue] = useState<SchemePage | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [detail, setDetail] = useState<SchemeDetail | null>(null);
  const [nav, setNav] = useState<NavPoint[]>([]);
  const [transparency, setTransparency] = useState<Transparency | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState("");

  useEffect(() => {
    setQuery(initialQuery);
    setPage(0);
  }, [initialQuery]);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError("");
    const params = new URLSearchParams({
      limit: String(PAGE_SIZE),
      offset: String(page * PAGE_SIZE),
    });
    if (fundType) params.set("fund_type", fundType);
    else if (enableFilters && filterFundType) params.set("fund_type", filterFundType);
    if (query.trim()) params.set("q", query.trim());
    if (category.trim()) params.set("category", category.trim());
    if (plan.trim()) params.set("plan", plan.trim());
    if (option.trim()) params.set("option", option.trim());
    apiGet<SchemePage>(`/api/v1/schemes/search?${params.toString()}`, controller.signal)
      .then(setCatalogue)
      .catch((reason: unknown) => {
        if (reason instanceof Error && reason.name === "AbortError") return;
        setError(reason instanceof Error ? reason.message : "Unable to load fund catalogue.");
      })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [fundType, enableFilters, filterFundType, query, category, plan, option, page]);

  useEffect(() => {
    if (selectedId === null) {
      setDetail(null);
      setNav([]);
      setTransparency(null);
      return;
    }
    const controller = new AbortController();
    setDetailLoading(true);
    setDetailError("");
    Promise.all([
      apiGet<SchemeDetail>(`/api/v1/schemes/${selectedId}`, controller.signal),
      apiGet<{ items: NavPoint[] }>(`/api/v1/schemes/${selectedId}/nav?limit=100`, controller.signal),
      apiGet<Transparency>(`/api/v1/schemes/${selectedId}/transparency`, controller.signal),
    ])
      .then(([scheme, history, trust]) => {
        setDetail(scheme);
        setNav(history.items);
        setTransparency(trust);
      })
      .catch((reason: unknown) => {
        if (reason instanceof Error && reason.name === "AbortError") return;
        setDetailError(reason instanceof Error ? reason.message : "Unable to load scheme research.");
      })
      .finally(() => { if (!controller.signal.aborted) setDetailLoading(false); });
    return () => controller.abort();
  }, [selectedId]);

  const total = catalogue?.total ?? 0;
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const hasActiveFilters = Boolean(query.trim() || filterFundType || category.trim() || plan.trim() || option.trim());

  if (selectedId !== null) {
    return (
      <section className="fund-research">
        <button className="catalogue-back" onClick={() => setSelectedId(null)}><ArrowLeft size={15}/> Back to catalogue</button>
        {detailLoading && <div className="catalogue-message"><RefreshCw className="spin" size={17}/> Loading source-backed scheme details…</div>}
        {detailError && <div className="catalogue-message error-message">{detailError}</div>}
        {detail && (
          <>
            <div className="fund-detail-heading">
              <div>
                <div className="eyebrow">SCHEME PROFILE · {detail.provider_scheme_code}</div>
                <h2>{detail.name}</h2>
                <p>{detail.category || "Category not supplied"} · {detail.plan || "Plan not supplied"} · {detail.option || "Option not supplied"}</p>
              </div>
              <div className="fund-detail-type">{detail.fund_type === "sif" ? "SIF" : "MUTUAL FUND"}</div>
            </div>
            <div className="fund-metric-grid">
              <div className="fund-metric"><span>DATA TRUST STATE</span><strong><TrustState state={transparency?.nav.quality_state || "unknown"}/></strong></div>
              <div className="fund-metric"><span>LATEST NAV DATE</span><strong>{transparency?.nav.latest_effective_date || "Not available"}</strong></div>
              <div className="fund-metric"><span>NAV OBSERVATIONS</span><strong>{transparency?.coverage.nav_observations ?? "—"}</strong></div>
              <div className="fund-metric"><span>DATA SOURCE</span><strong>{detail.source.provider_name || "Not available"}</strong></div>
            </div>
            <div className="fund-detail-grid">
              <section className="data-panel">
                <div className="data-panel-heading"><div><span className="eyebrow">IDENTITY & PROVENANCE</span><h3>Scheme identifiers</h3></div><ShieldCheck size={18}/></div>
                {detail.identifiers.length ? detail.identifiers.map((item, index) => (
                  <div className="identifier-row" key={`${item.type}-${item.value}-${index}`}>
                    <div><strong>{item.value}</strong><small>{item.type}</small></div>
                    <span>{item.valid_from || "Start date unknown"} → {item.valid_to || "Current"}</span>
                  </div>
                )) : <p className="muted-copy">No identifiers are recorded.</p>}
                <div className="source-note"><Database size={14}/><span>{detail.source.provider_code || "Source not linked"} · {detail.source.authority || "Authority not classified"}</span></div>
              </section>
              <section className="data-panel">
                <div className="data-panel-heading"><div><span className="eyebrow">DATA TRANSPARENCY</span><h3>Verification status</h3></div><ShieldCheck size={18}/></div>
                <div className="trust-explanation"><TrustState state={transparency?.nav.quality_state || "unknown"}/><p>{transparency?.nav.quality_reason || "No NAV quality assessment is available."}</p></div>
                <div className="identifier-row"><div><strong>Freshness</strong><small>Latest observation check</small></div><span>{transparency?.nav.freshness_assessment || "Not assessed"}</span></div>
                <div className="identifier-row"><div><strong>Retrieved</strong><small>Source capture time</small></div><span>{formatTimestamp(transparency?.nav.latest_retrieved_at || null)}</span></div>
              </section>
            </div>
            <NavHistoryChart points={nav}/>
            <section className="data-panel nav-history-panel">
              <div className="data-panel-heading"><div><span className="eyebrow">HISTORICAL OBSERVATIONS</span><h3>NAV history</h3></div><span className="muted-meta">{nav.length} latest records</span></div>
              {nav.length ? (
                <div className="nav-table-wrap"><table className="nav-table"><thead><tr><th>Effective date</th><th>NAV</th><th>Quality</th><th>Retrieved</th><th>Parser</th><th>Archive integrity</th></tr></thead><tbody>
                  {nav.map((item, index) => <tr key={`${item.effective_date}-${index}`}><td>{item.effective_date}</td><td className="mono-value">{item.currency} {item.nav}</td><td><TrustState state={item.quality_state}/></td><td>{formatTimestamp(item.retrieved_at)}</td><td>{item.parser_version}</td><td>{item.source_archive ? <span className="archive-digest" title={item.source_archive.sha256}>{item.source_archive.sha256.slice(0, 12)}…<small>{item.source_archive.byte_size.toLocaleString("en-IN")} bytes</small></span> : "Not linked"}</td></tr>)}
                </tbody></table></div>
              ) : <p className="muted-copy">No NAV observations are available for this scheme.</p>}
            </section>
            {detail.metadata_history.length > 0 && (
              <section className="data-panel nav-history-panel">
                <div className="data-panel-heading"><div><span className="eyebrow">EFFECTIVE-DATED RECORD</span><h3>Metadata history</h3></div></div>
                {detail.metadata_history.map((item, index) => <div className="identifier-row" key={`${item.effective_date}-${index}`}><div><strong>{item.name}</strong><small>{item.plan || "Plan unavailable"} · {item.option || "Option unavailable"}</small></div><span>{item.effective_date}</span></div>)}
              </section>
            )}
          </>
        )}
      </section>
    );
  }

  return (
    <section className="fund-catalogue">
      <div className="catalogue-toolbar">
        <div className="catalogue-count"><strong>{loading ? "—" : total.toLocaleString("en-IN")}</strong><span>schemes in catalogue</span></div>
        <label className="catalogue-search"><Search size={16}/><input value={query} onChange={(event) => { setQuery(event.target.value); setPage(0); }} placeholder="Search scheme name, provider code or ISIN…" aria-label="Search scheme name, provider code or ISIN"/><kbd>SEARCH</kbd></label>
      </div>
      {enableFilters && (
        <div className="screener-filters">
          <div className="screener-filter-heading"><div><span className="eyebrow">SUPPORTED FILTERS</span><strong>Scheme metadata</strong></div><span>Performance and risk filters unlock when validated observations are available.</span></div>
          <div className="screener-filter-inputs">
            <label>Fund type<select value={filterFundType} onChange={(event) => { setFilterFundType(event.target.value as FundType | ""); setPage(0); }}><option value="">All types</option><option value="mutual_fund">Mutual Funds</option><option value="sif">SIF</option></select></label>
            <label>Category<input value={category} onChange={(event) => { setCategory(event.target.value); setPage(0); }} placeholder="e.g. Equity"/></label>
            <label>Plan<input value={plan} onChange={(event) => { setPlan(event.target.value); setPage(0); }} placeholder="e.g. Direct Plan"/></label>
            <label>Option<input value={option} onChange={(event) => { setOption(event.target.value); setPage(0); }} placeholder="e.g. Growth"/></label>
            <button onClick={() => { setFilterFundType(""); setCategory(""); setPlan(""); setOption(""); setQuery(""); setPage(0); }}>Clear filters</button>
          </div>
        </div>
      )}
      {error && <div className="catalogue-message error-message"><Database size={17}/><div><strong>Catalogue unavailable</strong><small>{error}</small></div></div>}
      {loading && <div className="catalogue-message"><RefreshCw className="spin" size={17}/> Loading official scheme catalogue…</div>}
      {!loading && !error && catalogue && catalogue.items.length === 0 && (
        <div className="catalogue-empty">
          <div className="empty-icon"><Database size={24}/></div>
          <span className="eyebrow">NO SCHEME RECORDS PUBLISHED</span>
          <h2>{hasActiveFilters ? "No schemes match these filters" : "The catalogue is awaiting approved data"}</h2>
          <p>{hasActiveFilters ? "Try changing or clearing the search and selected metadata filters." : "Fundscope Pro does not display sample financial records. This catalogue will populate after official source data is ingested, validated and approved for publication."}</p>
          {hasActiveFilters && <button className="secondary-action" onClick={() => { setQuery(""); setFilterFundType(""); setCategory(""); setPlan(""); setOption(""); setPage(0); }}>Clear search and filters</button>}
        </div>
      )}
      {!loading && !error && catalogue && catalogue.items.length > 0 && (
        <>
          <div className="catalogue-table-wrap"><table className="catalogue-table"><thead><tr><th>SCHEME</th><th>CATEGORY</th><th>PLAN</th><th>OPTION</th><th></th></tr></thead><tbody>
            {catalogue.items.map((scheme) => (
              <tr key={scheme.id} onClick={() => setSelectedId(scheme.id)}>
                <td><button className="scheme-link" onClick={() => setSelectedId(scheme.id)}>{scheme.name}<small>{scheme.provider_scheme_code}</small></button></td>
                <td>{scheme.category || "—"}</td><td>{scheme.plan || "—"}</td><td>{scheme.option || "—"}</td>
                <td><button className="row-open" aria-label={`Open ${scheme.name}`} onClick={() => setSelectedId(scheme.id)}><ChevronRight size={16}/></button></td>
              </tr>
            ))}
          </tbody></table></div>
          <div className="catalogue-pagination"><span>Showing {page * PAGE_SIZE + 1}–{Math.min((page + 1) * PAGE_SIZE, total)} of {total.toLocaleString("en-IN")}</span><div><button disabled={page === 0} onClick={() => setPage((value) => Math.max(0, value - 1))}><ChevronLeft size={15}/> Previous</button><span>Page {page + 1} / {pageCount}</span><button disabled={(page + 1) * PAGE_SIZE >= total} onClick={() => setPage((value) => value + 1)}>Next <ChevronRight size={15}/></button></div></div>
        </>
      )}
      <div className="catalogue-footnote"><Clock3 size={13}/> Values are shown with their source and quality state. No investment recommendation is implied.</div>
    </section>
  );
}
