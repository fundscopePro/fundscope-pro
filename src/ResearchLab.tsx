import { useEffect, useState } from "react";
import { Activity, AlertCircle, BarChart3, Calculator, Database, ShieldCheck } from "lucide-react";

type Readiness = {
  coverage: {
    active_schemes: number;
    nav_observations: number;
    nav_quality_states: Record<string, number>;
  };
  latest_data: {
    effective_date: string | null;
    freshness_assessment: string;
  };
};

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "https://fundscope-pro-api.onrender.com").replace(/\/$/, "");

const methods = [
  {
    name: "CAGR",
    group: "PERFORMANCE",
    formula: "(Ending total-return value / Beginning total-return value)^(365.25 / elapsed days) − 1",
    needs: "Distribution-adjusted fund total-return series and exact period boundaries.",
    guardrail: "Raw NAV alone can understate returns when distributions are paid. Do not use unadjusted NAV as total return.",
  },
  {
    name: "Rolling returns",
    group: "PERFORMANCE",
    formula: "TRI(t) / TRI(t − window) − 1",
    needs: "Continuous total-return observations, documented windows and aligned valuation dates.",
    guardrail: "Show observation coverage and missing periods; never interpolate missing NAVs or TRI values.",
  },
  {
    name: "Annualised volatility",
    group: "RISK",
    formula: "Standard deviation(periodic returns) × √(periods per year)",
    needs: "Consistent periodic total returns and a documented annualisation convention.",
    guardrail: "Annualisation depends on observation frequency. Daily and monthly series must not share an assumed factor.",
  },
  {
    name: "Sharpe ratio",
    group: "RISK-ADJUSTED",
    formula: "(Annualised portfolio return − aligned risk-free rate) / Annualised volatility",
    needs: "Total-return series, matching risk-free rate observations and a consistent frequency.",
    guardrail: "The risk-free series, compounding convention and observation window must be disclosed.",
  },
  {
    name: "Beta",
    group: "MARKET RISK",
    formula: "Covariance(fund returns, benchmark TRI returns) / Variance(benchmark TRI returns)",
    needs: "Synchronized fund total returns and the correct benchmark total-return index.",
    guardrail: "Benchmark choice and date alignment materially affect beta. Price-only indices are not interchangeable with TRI.",
  },
  {
    name: "Maximum drawdown",
    group: "DRAWDOWN",
    formula: "Minimum over time of (Value(t) / Running peak(t)) − 1",
    needs: "A continuous, distribution-adjusted total-return value series.",
    guardrail: "Report the measurement window and recovery context; do not calculate from sparse or unadjusted values.",
  },
];

async function getReadiness(signal: AbortSignal): Promise<Readiness> {
  const response = await fetch(`${API_BASE}/api/v1/transparency/overview`, {
    signal,
    headers: { Accept: "application/json" },
  });
  if (!response.ok) throw new Error(`Readiness API returned ${response.status}`);
  return response.json() as Promise<Readiness>;
}

export function ResearchLab() {
  const [readiness, setReadiness] = useState<Readiness | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    getReadiness(controller.signal)
      .then(setReadiness)
      .catch((reason: unknown) => {
        if (reason instanceof Error && reason.name === "AbortError") return;
        setError(reason instanceof Error ? reason.message : "Data readiness could not be loaded.");
      });
    return () => controller.abort();
  }, []);

  const verifiedCount = readiness?.coverage.nav_quality_states.verified ?? 0;
  const unverifiedCount = readiness?.coverage.nav_quality_states.unverified ?? 0;
  const discrepancyCount = readiness?.coverage.nav_quality_states.discrepancy ?? 0;

  return (
    <section className="research-lab">
      <div className="research-lab-intro">
        <div><div className="eyebrow">REPRODUCIBLE · VERSIONED · EVIDENCE-LED</div><h2>Research begins with methodology.</h2><p>Fundscope Pro will calculate performance and risk only from appropriately adjusted, quality-qualified observations. This workspace documents the calculation contract before publishing results.</p></div>
        <div className="research-lab-mark"><Calculator size={24}/><span>METHOD FIRST</span></div>
      </div>

      <div className="research-readiness">
        <div className="data-panel readiness-panel"><span className="eyebrow">NAV OBSERVATIONS</span><strong>{readiness ? readiness.coverage.nav_observations.toLocaleString("en-IN") : "—"}</strong><small>Source-linked records in current database</small></div>
        <div className="data-panel readiness-panel"><span className="eyebrow">PRIMARY VERIFIED</span><strong>{readiness ? verifiedCount.toLocaleString("en-IN") : "—"}</strong><small>Eligible for future analytics after full checks</small></div>
        <div className="data-panel readiness-panel"><span className="eyebrow">UNVERIFIED</span><strong>{readiness ? unverifiedCount.toLocaleString("en-IN") : "—"}</strong><small>Not eligible for verified performance</small></div>
        <div className="data-panel readiness-panel"><span className="eyebrow">DISCREPANCIES</span><strong>{readiness ? discrepancyCount.toLocaleString("en-IN") : "—"}</strong><small>Requires reconciliation before use</small></div>
      </div>
      {error && <div className="catalogue-message error-message"><AlertCircle size={16}/>{error}</div>}

      <div className="research-readiness-banner">
        <ShieldCheck size={18}/><div><strong>Analytics are not yet enabled</strong><p>Production NAV ingestion is paused. Total-return adjustments, benchmark TRI mapping, risk-free-rate inputs and methodology validation must be completed before numerical analytics are published.</p></div>
      </div>

      <div className="transparency-section-heading"><div><span className="eyebrow">CALCULATION CONTRACT</span><h3>Research methodologies</h3></div><span className="muted-meta">Definitions are visible; results remain disabled</span></div>
      <div className="research-method-grid">
        {methods.map((method) => (
          <article className="research-method-card" key={method.name}>
            <div className="research-method-top"><span>{method.group}</span><BarChart3 size={16}/></div>
            <h3>{method.name}</h3>
            <div className="research-formula">{method.formula}</div>
            <div className="research-method-detail"><strong>Required inputs</strong><p>{method.needs}</p></div>
            <div className="research-method-detail guardrail-detail"><strong>Methodology guardrail</strong><p>{method.guardrail}</p></div>
            <div className="research-method-status"><span className="status-dot muted-dot"/> NOT COMPUTED</div>
          </article>
        ))}
      </div>

      <section className="data-panel research-inputs-panel">
        <div className="data-panel-heading"><div><span className="eyebrow">DEPENDENCY REGISTER</span><h3>Inputs required before analytics</h3></div><Database size={18}/></div>
        <div className="research-input-row"><div><strong>Distribution-adjusted total-return series</strong><small>Fund NAV plus distributions and corporate-action treatment</small></div><span>NOT AVAILABLE</span></div>
        <div className="research-input-row"><div><strong>Benchmark total-return indices</strong><small>Scheme-specific benchmark mapping and TRI observations</small></div><span>NOT CONNECTED</span></div>
        <div className="research-input-row"><div><strong>Risk-free rate series</strong><small>Documented source, frequency and compounding convention</small></div><span>NOT CONNECTED</span></div>
        <div className="research-input-row"><div><strong>Methodology versioning and regression suite</strong><small>Known-answer tests, date alignment, missing-data and annualisation tests</small></div><span>IN PROGRESS</span></div>
      </section>
      <div className="research-lab-footnote"><Activity size={14}/><span>Latest NAV effective date: {readiness?.latest_data.effective_date || "not available"} · Freshness: {readiness?.latest_data.freshness_assessment.replaceAll("_", " ") || "not assessed"}</span></div>
    </section>
  );
}
