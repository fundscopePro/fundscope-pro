import { useEffect, useState } from "react";
import { Activity, CheckCircle2, Clock3, Database, FileCheck2, RefreshCw, ShieldCheck } from "lucide-react";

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
  quality_checks: { status_counts: Record<string, number> };
  trust_policy: {
    verified_requires_primary_source_validation: boolean;
    cross_checked_requires_independent_source: boolean;
    secondary_sources_require_licensing_or_permission: boolean;
    raw_archive_objects_are_private: boolean;
    no_sample_financial_data: boolean;
  };
};

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "https://fundscope-pro-api.onrender.com").replace(/\/$/, "");

async function getJson<T>(path: string, signal: AbortSignal): Promise<T> {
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

function timestamp(value: string | null) {
  if (!value) return "Not available";
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime())
    ? value
    : parsed.toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });
}

export function TransparencyDashboard() {
  const [sources, setSources] = useState<Source[]>([]);
  const [overview, setOverview] = useState<Overview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    Promise.all([
      getJson<Source[]>("/api/v1/sources", controller.signal),
      getJson<Overview>("/api/v1/transparency/overview", controller.signal),
    ])
      .then(([sourceRows, summary]) => {
        setSources(sourceRows);
        setOverview(summary);
      })
      .catch((reason: unknown) => {
        if (reason instanceof Error && reason.name === "AbortError") return;
        setError(reason instanceof Error ? reason.message : "Unable to load transparency data.");
      })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, []);

  if (loading) {
    return <div className="transparency-loading"><RefreshCw className="spin" size={17}/> Loading data transparency overview…</div>;
  }
  if (error || !overview) {
    return <div className="catalogue-message error-message"><Database size={17}/><div><strong>Transparency data unavailable</strong><small>{error || "The API did not return a transparency summary."}</small></div></div>;
  }

  const runTotal = Object.values(overview.ingestion_runs.status_counts).reduce((sum, count) => sum + count, 0);
  const checkTotal = Object.values(overview.quality_checks.status_counts).reduce((sum, count) => sum + count, 0);

  return (
    <section className="transparency-dashboard">
      <div className="transparency-intro">
        <div><div className="eyebrow">EVIDENCE · PROVENANCE · ACCOUNTABILITY</div><h2>Know where every figure comes from.</h2><p>Fundscope Pro reports source, retrieval history and quality state alongside financial observations. Missing evidence is shown as missing—not estimated or invented.</p></div>
        <div className="transparency-stamp"><ShieldCheck size={22}/><span>TRANSPARENCY BY DESIGN</span></div>
      </div>

      <div className="transparency-metrics">
        <div className="transparency-metric"><span>ACTIVE SCHEMES</span><strong>{overview.coverage.active_schemes.toLocaleString("en-IN")}</strong><small>Official scheme catalogue</small></div>
        <div className="transparency-metric"><span>NAV OBSERVATIONS</span><strong>{overview.coverage.nav_observations.toLocaleString("en-IN")}</strong><small>Stored source-linked records</small></div>
        <div className="transparency-metric"><span>INGESTION RUNS</span><strong>{runTotal.toLocaleString("en-IN")}</strong><small>Recorded attempts</small></div>
        <div className="transparency-metric"><span>QUALITY CHECKS</span><strong>{checkTotal.toLocaleString("en-IN")}</strong><small>Persisted audit outcomes</small></div>
      </div>

      <div className="transparency-section-heading"><div><span className="eyebrow">SOURCE REGISTER</span><h3>Official data connections</h3></div><span className="muted-meta">No secondary source is treated as independent without review</span></div>
      <div className="source-register">
        {sources.map((source) => (
          <div className="source-register-row" key={source.code}>
            <div className="source-symbol"><Database size={17}/></div>
            <div className="source-main"><strong>{source.name}</strong><small>{source.code} · {source.dataset.toUpperCase()} · {source.role.toUpperCase()}</small><a href={source.source_url} target="_blank" rel="noreferrer">Official source <span>↗</span></a></div>
            <div className="source-status-column"><span className={`source-state ${source.status === "completed" || source.status === "completed_with_warnings" ? "source-state-active" : "source-state-pending"}`}>{source.status.replaceAll("_", " ")}</span><small>{source.configured ? "Provider configured" : "Provider not yet initialised"}</small><small>Usage terms: {source.usage_terms_status.replaceAll("_", " ")}</small><small>Last run: {timestamp(source.last_run_at)}</small></div>
          </div>
        ))}
      </div>

      <div className="transparency-section-heading"><div><span className="eyebrow">TRUST & VERIFICATION</span><h3>How data is classified</h3></div></div>
      <div className="trust-policy-grid">
        <div className="trust-policy-card"><span className="trust-state trust-verified">Verified</span><h4>Primary-source validation</h4><p>Reserved for observations validated against the authoritative primary source, including scheme identity, effective date, schema and payload integrity checks.</p></div>
        <div className="trust-policy-card"><span className="trust-state">Cross-checked</span><h4>Independent corroboration</h4><p>Requires agreement with a genuinely independent, eligible source. Republished or syndicated copies do not count as independent evidence.</p></div>
        <div className="trust-policy-card"><span className="trust-state trust-unverified">Unverified</span><h4>Source captured, not reconciled</h4><p>The source payload is archived and traceable, but independent reconciliation has not yet been completed.</p></div>
        <div className="trust-policy-card"><span className="trust-state trust-discrepancy">Discrepancy</span><h4>Conflicting observations</h4><p>A conflicting value is retained as an issue for review. Previously stored NAV is not silently overwritten.</p></div>
        <div className="trust-policy-card"><span className="trust-state">Stale / not assessed</span><h4>Freshness is explicit</h4><p>Freshness is not claimed until a documented assessment rule is implemented and supported by source publication or retrieval evidence.</p></div>
      </div>

      <div className="transparency-bottom-grid">
        <section className="data-panel">
          <div className="data-panel-heading"><div><span className="eyebrow">LATEST OBSERVATION</span><h3>Data freshness</h3></div><Clock3 size={18}/></div>
          <div className="freshness-date">{overview.latest_data.effective_date || "No NAV date available"}</div>
          <div className="freshness-line"><span>Retrieved</span><strong>{timestamp(overview.latest_data.retrieved_at)}</strong></div>
          <div className="freshness-line"><span>Assessment</span><strong>{overview.latest_data.freshness_assessment.replaceAll("_", " ")}</strong></div>
        </section>
        <section className="data-panel">
          <div className="data-panel-heading"><div><span className="eyebrow">GOVERNANCE CONTROLS</span><h3>Publication safeguards</h3></div><FileCheck2 size={18}/></div>
          <div className="governance-row"><CheckCircle2 size={15}/><span>Primary-source identity, date, schema and integrity checks required for Verified status</span></div>
          <div className="governance-row"><CheckCircle2 size={15}/><span>Independent eligible-source agreement required for Cross-checked status</span></div>
          <div className="governance-row"><CheckCircle2 size={15}/><span>Licensed or permissioned secondary sources only</span></div>
          <div className="governance-row"><CheckCircle2 size={15}/><span>Raw source archives remain private</span></div>
          <div className="governance-row"><CheckCircle2 size={15}/><span>No sample financial data or invented performance</span></div>
        </section>
      </div>

      <section className="data-panel recent-runs-panel">
        <div className="data-panel-heading"><div><span className="eyebrow">AUDIT TRAIL</span><h3>Recent ingestion runs</h3></div><Activity size={18}/></div>
        {overview.ingestion_runs.recent.length ? (
          <div className="nav-table-wrap"><table className="nav-table"><thead><tr><th>RUN</th><th>PROVIDER</th><th>DATASET</th><th>STATUS</th><th>SEEN</th><th>WRITTEN</th><th>STARTED</th></tr></thead><tbody>
            {overview.ingestion_runs.recent.map((run) => <tr key={run.id}><td className="mono-value">#{run.id}</td><td>{run.provider_code}</td><td>{run.dataset}</td><td><span className={`source-state ${run.status === "completed" ? "source-state-active" : "source-state-pending"}`}>{run.status.replaceAll("_", " ")}</span></td><td>{run.records_seen}</td><td>{run.records_written}</td><td>{timestamp(run.started_at)}</td></tr>)}
          </tbody></table></div>
        ) : <p className="muted-copy">No ingestion runs have been recorded. No production NAV ingestion has been performed.</p>}
      </section>
    </section>
  );
}
