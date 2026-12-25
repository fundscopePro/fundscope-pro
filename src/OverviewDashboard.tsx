import { useEffect, useState } from "react";
import { Activity, AlertCircle, ArrowUpRight, Database, RefreshCw, ShieldCheck } from "lucide-react";

type Overview = {
  coverage: {
    active_schemes: number;
    nav_observations: number;
    nav_quality_states: Record<string, number>;
  };
  latest_data: {
    effective_date: string | null;
    retrieved_at: string | null;
    freshness_assessment: string;
  };
  ingestion_runs: {
    status_counts: Record<string, number>;
    recent: {
      id: number;
      provider_code: string;
      dataset: string;
      status: string;
      records_seen: number;
      records_written: number;
      started_at: string | null;
      finished_at: string | null;
    }[];
  };
  trust_policy: {
    verified_requires_primary_source_validation: boolean;
    cross_checked_requires_independent_source: boolean;
    raw_archive_objects_are_private: boolean;
  };
};

type Source = {
  code: string;
  name: string;
  role: string;
  dataset: string;
  source_url: string;
  configured: boolean;
  status: string;
  last_run_at: string | null;
  usage_terms_status: string;
};

type DashboardData = { overview: Overview; sources: Source[] };

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "https://fundscope-pro-api.onrender.com").replace(/\/$/, "");

async function loadDashboard(signal: AbortSignal): Promise<DashboardData> {
  const [overviewResponse, sourcesResponse] = await Promise.all([
    fetch(`${API_BASE}/api/v1/transparency/overview`, { signal, headers: { Accept: "application/json" } }),
    fetch(`${API_BASE}/api/v1/sources`, { signal, headers: { Accept: "application/json" } }),
  ]);
  if (!overviewResponse.ok || !sourcesResponse.ok) {
    throw new Error(`Research API unavailable (overview ${overviewResponse.status}, sources ${sourcesResponse.status}). Deployment or schema readiness may be pending.`);
  }
  const [overview, sources] = await Promise.all([
    overviewResponse.json() as Promise<Overview>,
    sourcesResponse.json() as Promise<Source[]>,
  ]);
  return { overview, sources };
}

function formatDate(value: string | null) {
  if (!value) return "Not available";
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime())
    ? value
    : parsed.toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });
}

function Metric({ label, value, note }: { label: string; value: string; note: string }) {
  return <div className="data-panel overview-metric"><span className="eyebrow">{label}</span><strong>{value}</strong><small>{note}</small></div>;
}

export function OverviewDashboard() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    loadDashboard(controller.signal)
      .then((result) => { setData(result); setError(""); })
      .catch((reason: unknown) => {
        if (reason instanceof Error && reason.name === "AbortError") return;
        setError(reason instanceof Error ? reason.message : "Research data could not be loaded.");
      })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, []);

  const coverage = data?.overview.coverage;
  const quality = coverage?.nav_quality_states ?? {};
  const sources = data?.sources ?? [];

  return (
    <section className="overview-dashboard">
      <section className="welcome-panel">
        <div className="welcome-copy"><div className="panel-kicker"><ShieldCheck size={14}/> BUILT AROUND EVIDENCE</div><h2>See the data.<br/><em>Understand the fund.</em></h2><p>Research Indian Mutual Funds and Specialised Investment Funds through transparent sources, traceable observations and reproducible analysis.</p><div className="welcome-actions"><span className="overview-live-label"><span className="status-dot"/> LIVE DATA STATUS</span><span className="overview-live-label">NO SYNTHETIC FIGURES</span></div></div>
        <div className="welcome-art"><div className="orbit orbit-one"/><div className="orbit orbit-two"/><div className="orbit-core"><Database size={30}/><span>DATA FIRST</span></div><div className="orbit-tag tag-top">SOURCE TRACEABLE</div><div className="orbit-tag tag-bottom">METHODOLOGY LED</div></div>
      </section>

      {error && <div className="catalogue-message error-message"><AlertCircle size={16}/><span>{error} No sample figures are shown.</span></div>}
      {loading && <div className="catalogue-message"><RefreshCw className="spin" size={16}/> Loading live research status…</div>}

      <div className="section-heading"><div><span className="eyebrow">LIVE PLATFORM COVERAGE</span><h2>Research data snapshot</h2></div><span className="muted-meta">API-reported · Not a performance ranking</span></div>
      <section className="overview-metric-grid">
        <Metric label="ACTIVE SCHEMES" value={coverage ? coverage.active_schemes.toLocaleString("en-IN") : "—"} note="Current searchable scheme records"/>
        <Metric label="NAV OBSERVATIONS" value={coverage ? coverage.nav_observations.toLocaleString("en-IN") : "—"} note="Stored source-linked NAV records"/>
        <Metric label="PRIMARY VERIFIED" value={quality.verified !== undefined ? quality.verified.toLocaleString("en-IN") : "—"} note="Only after primary-source validation"/>
        <Metric label="UNVERIFIED / DISPUTED" value={coverage ? ((quality.unverified ?? 0) + (quality.discrepancy ?? 0)).toLocaleString("en-IN") : "—"} note="Requires further quality review"/>
      </section>

      <section className="overview-detail-grid">
        <div className="data-panel overview-source-panel">
          <div className="data-panel-heading"><div><span className="eyebrow">OFFICIAL FEED REGISTER</span><h3>Source connections</h3></div><Database size={18}/></div>
          {sources.length ? sources.map((source) => <div className="overview-source-row" key={source.code}>
            <div><strong>{source.name}</strong><small>{source.code} · {source.role.toUpperCase()}</small><small>Usage terms: {source.usage_terms_status.replaceAll("_", " ")}</small><small>Last run: {formatDate(source.last_run_at)}</small></div>
            <div className="overview-source-status"><span className={source.configured ? "status-dot" : "status-dot muted-dot"}/><span>{source.status.replaceAll("_", " ").toUpperCase()}</span></div>
          </div>) : <p className="muted-copy">Source register is not available.</p>}
        </div>
        <div className="data-panel overview-freshness-panel">
          <div className="data-panel-heading"><div><span className="eyebrow">DATA FRESHNESS</span><h3>Latest observation</h3></div><Activity size={18}/></div>
          <div className="overview-freshness-date">{data?.overview.latest_data.effective_date || "Not available"}</div>
          <div className="identifier-row"><div><strong>Retrieved at</strong><small>Source capture timestamp</small></div><span>{formatDate(data?.overview.latest_data.retrieved_at || null)}</span></div>
          <div className="identifier-row"><div><strong>Freshness</strong><small>Provider-specific assessment</small></div><span>{(data?.overview.latest_data.freshness_assessment || "not assessed").replaceAll("_", " ")}</span></div>
          <div className="overview-trust-note"><ShieldCheck size={15}/><span>Trust status is separate from freshness. A recent observation can still be unverified.</span></div>
        </div>
      </section>

      <div className="integrity-panel"><div className="integrity-icon"><ShieldCheck size={20}/></div><div><span className="eyebrow">DATA INTEGRITY</span><h3>No sample financial figures. No invented performance.</h3><p>Every NAV observation retains its source and quality state. Verified status requires primary-source validation; cross-checked status requires genuinely independent evidence.</p></div><span className="text-action">DATA TRANSPARENCY <ArrowUpRight size={14}/></span></div>
      <div className="overview-footer-note">Latest NAV effective date: {data?.overview.latest_data.effective_date || "not available"} · Retrieved: {formatDate(data?.overview.latest_data.retrieved_at || null)}</div>
    </section>
  );
}
