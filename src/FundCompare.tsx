import { useEffect, useState } from "react";
import { ArrowDown, Check, Plus, RefreshCw, Search, X } from "lucide-react";

type Scheme = {
  id: number;
  name: string;
  fund_type: "mutual_fund" | "sif";
  provider_scheme_code: string;
  category: string | null;
  plan: string | null;
  option: string | null;
};
type SchemePage = { items: Scheme[]; total: number };
type NavPoint = {
  effective_date: string;
  nav: string;
  currency: string;
  quality_state: string;
  source_url: string;
  retrieved_at: string | null;
};
type NavSeries = { scheme: Scheme; points: NavPoint[] };

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "https://fundscope-pro-api.onrender.com").replace(/\/$/, "");

async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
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

export function FundCompare() {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Scheme[]>([]);
  const [total, setTotal] = useState(0);
  const [selected, setSelected] = useState<Scheme[]>([]);
  const [series, setSeries] = useState<NavSeries[]>([]);
  const [loading, setLoading] = useState(true);
  const [seriesLoading, setSeriesLoading] = useState(false);
  const [error, setError] = useState("");
  const [seriesError, setSeriesError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError("");
    const params = new URLSearchParams({ limit: "100", offset: "0" });
    if (query.trim()) params.set("q", query.trim());
    getJson<SchemePage>(`/api/v1/schemes/search?${params.toString()}`, controller.signal)
      .then((page) => {
        setResults(page.items);
        setTotal(page.total);
      })
      .catch((reason: unknown) => {
        if (reason instanceof Error && reason.name === "AbortError") return;
        setError(reason instanceof Error ? reason.message : "Unable to load schemes.");
      })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [query]);

  useEffect(() => {
    if (!selected.length) {
      setSeries([]);
      setSeriesError("");
      return;
    }
    const controller = new AbortController();
    setSeriesLoading(true);
    setSeries([]);
    setSeriesError("");
    Promise.all(selected.map(async (scheme) => {
      const history = await getJson<{ items: NavPoint[] }>(
        `/api/v1/schemes/${scheme.id}/nav?limit=500`,
        controller.signal,
      );
      return { scheme, points: history.items };
    }))
      .then(setSeries)
      .catch((reason: unknown) => {
        if (reason instanceof Error && reason.name === "AbortError") return;
        setSeriesError(reason instanceof Error ? reason.message : "Unable to load NAV observations.");
      })
      .finally(() => { if (!controller.signal.aborted) setSeriesLoading(false); });
    return () => controller.abort();
  }, [selected]);

  const addScheme = (scheme: Scheme) => {
    if (selected.some((item) => item.id === scheme.id) || selected.length >= 4) return;
    setSelected((current) => [...current, scheme]);
  };
  const removeScheme = (schemeId: number) => {
    setSelected((current) => current.filter((item) => item.id !== schemeId));
  };

  const dates = Array.from(
    new Set(series.flatMap((item) => item.points.map((point) => point.effective_date))),
  ).sort((a, b) => b.localeCompare(a));

  return (
    <section className="compare-workspace">
      <div className="compare-intro">
        <div><div className="eyebrow">SIDE-BY-SIDE RESEARCH</div><h2>Compare source-backed NAV observations.</h2><p>Choose up to four schemes. Dates are aligned exactly; missing observations stay blank. This view does not treat raw NAV levels as investment performance.</p></div>
        <div className="compare-limit">UP TO 4 SCHEMES</div>
      </div>

      <div className="compare-picker-grid">
        <section className="data-panel compare-picker">
          <div className="data-panel-heading"><div><span className="eyebrow">SCHEME UNIVERSE</span><h3>Add schemes</h3></div><Search size={17}/></div>
          <label className="catalogue-search compare-search"><Search size={15}/><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search MF or SIF schemes…" aria-label="Search schemes to compare"/></label>
          {error && <p className="compare-error">{error}</p>}
          {loading && <div className="compare-loading"><RefreshCw className="spin" size={15}/> Loading schemes…</div>}
          {!loading && !error && !results.length && <p className="muted-copy">No scheme records are currently available. No sample schemes are inserted.</p>}
          <div className="compare-results">
            {results.filter((scheme) => !selected.some((item) => item.id === scheme.id)).slice(0, 20).map((scheme) => (
              <div className="compare-result-row" key={scheme.id}>
                <div><strong>{scheme.name}</strong><small>{scheme.fund_type === "sif" ? "SIF" : "MUTUAL FUND"} · {scheme.category || "Category unavailable"}</small></div>
                <button disabled={selected.length >= 4} onClick={() => addScheme(scheme)} aria-label={`Add ${scheme.name}`}><Plus size={15}/></button>
              </div>
            ))}
          </div>
          <div className="compare-picker-foot">{total.toLocaleString("en-IN")} schemes indexed · first 20 matches shown</div>
        </section>

        <section className="data-panel compare-selected">
          <div className="data-panel-heading"><div><span className="eyebrow">COMPARISON SET</span><h3>Selected schemes</h3></div><span className="muted-meta">{selected.length}/4</span></div>
          {!selected.length && <div className="compare-empty-selection">Add schemes from the catalogue to begin an aligned NAV comparison.</div>}
          {selected.map((scheme, index) => (
            <div className="compare-selected-row" key={scheme.id}>
              <span className="compare-index">{index + 1}</span>
              <div><strong>{scheme.name}</strong><small>{scheme.provider_scheme_code} · {scheme.fund_type === "sif" ? "SIF" : "MF"}</small></div>
              <button onClick={() => removeScheme(scheme.id)} aria-label={`Remove ${scheme.name}`}><X size={14}/></button>
            </div>
          ))}
          {selected.length > 0 && <button className="compare-clear" onClick={() => setSelected([])}>Clear comparison</button>}
        </section>
      </div>

      <section className="data-panel compare-table-panel">
        <div className="data-panel-heading"><div><span className="eyebrow">ALIGNED OBSERVATIONS</span><h3>NAV comparison</h3></div><span className="muted-meta">Raw NAV · not total return</span></div>
        {seriesLoading && <div className="compare-loading"><RefreshCw className="spin" size={15}/> Loading NAV history…</div>}
        {seriesError && <p className="compare-error">{seriesError}</p>}
        {!seriesLoading && selected.length > 0 && series.length > 0 && dates.length === 0 && <p className="muted-copy">No NAV observations are available for the selected schemes.</p>}
        {!selected.length && <p className="muted-copy">Select at least one scheme to inspect available source-backed NAV observations.</p>}
        {!seriesLoading && dates.length > 0 && (
          <div className="nav-table-wrap"><table className="nav-table compare-table"><thead><tr><th>DATE</th>{series.map((item) => <th key={item.scheme.id}>{item.scheme.name}</th>)}</tr></thead><tbody>
            {dates.map((date) => <tr key={date}><td className="mono-value">{date}</td>{series.map((item) => {
              const point = item.points.find((entry) => entry.effective_date === date);
              return <td key={item.scheme.id}>{point ? <div className="compare-nav-cell"><strong>{point.currency} {point.nav}</strong><span className={`trust-state trust-${point.quality_state}`}>{point.quality_state.replaceAll("_", " ")}</span></div> : <span className="compare-missing">—</span>}</td>;
            })}</tr>)}
          </tbody></table></div>
        )}
        <div className="compare-method-note"><ArrowDown size={13}/><span>Only identical effective dates are aligned. Missing dates are not interpolated. Raw NAV values are not comparable measures of fund performance.</span></div>
      </section>

      <div className="compare-safety-note"><Check size={15}/> Returns, rolling performance, risk ratios and benchmark comparisons remain disabled until validated total-return series and methodology are available.</div>
    </section>
  );
}
