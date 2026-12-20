import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

const API = import.meta.env.VITE_API_BASE_URL || "";
function App() {
  const [status,setStatus]=useState(null), [sources,setSources]=useState([]), [nav,setNav]=useState([]);
  const [error,setError]=useState("");
  useEffect(()=>{let active=true; async function load(){
    try {
      const [s,src,n]=await Promise.all([
        fetch(API+"/api/v1/status"),fetch(API+"/api/v1/sources"),fetch(API+"/api/v1/nav/latest?limit=100")
      ]);
      if(!s.ok||!src.ok||!n.ok) throw new Error("API returned an unsuccessful response. Check VITE_API_BASE_URL and backend availability.");
      const [sd,srcd,nd]=await Promise.all([s.json(),src.json(),n.json()]);
      if(active){setStatus(sd);setSources(srcd);setNav(nd);setError("");}
    } catch(e){if(active)setError(e.message||"Unable to reach Fundscope API.");}
  } load(); return ()=>{active=false};},[]);
  return <main className="shell">
    <header><div className="brand"><span className="mark">F</span><div><b>fundscope<span>pro</span></b><small>FINANCIAL INTELLIGENCE</small></div></div><span className="pill">SOURCE-TRACEABLE DATA</span></header>
    <section className="intro"><p className="eyebrow">INDIAN MUTUAL FUNDS & SPECIALISED INVESTMENT FUNDS</p><h1>Clarity begins with<br/><em>verified data.</em></h1><p className="sub">A transparent research workspace built around official disclosures, traceable observations and reproducible analytics.</p></section>
    {error&&<div className="notice"><b>Backend connection unavailable</b><span>{error}</span><small>Configure VITE_API_BASE_URL to point to the deployed FastAPI service. No financial figures are fabricated as a fallback.</small></div>}
    <section className="stats">
      <article><small>SCHEMES INGESTED</small><strong>{status?status.schemes:"—"}</strong><span>Official source records</span></article>
      <article><small>NAV OBSERVATIONS</small><strong>{status?status.nav_observations:"—"}</strong><span>Stored source observations</span></article>
      <article><small>INGESTION RUNS</small><strong>{status?status.ingestion_runs:"—"}</strong><span>Recorded ingestion history</span></article>
    </section>
    <section className="panel"><div className="section-head"><div><p className="eyebrow">DATA PIPELINE</p><h2>Source registry</h2></div><span className="muted">{sources.length} registered sources</span></div>
      <div className="source-list">{sources.map(s=><div className="source" key={s.code}><div><b>{s.name}</b><small>{s.data_scope}</small><a href={s.url} target="_blank" rel="noreferrer">{s.url}</a></div><span className={"state "+(s.status==="configured"?"ready":"pending")}>{s.status.replaceAll("-"," ")}</span></div>)}
      {!sources.length&&<p className="empty">Source registry will appear when the API is connected.</p>}</div>
    </section>
    <section className="panel"><div className="section-head"><div><p className="eyebrow">PRIMARY-SOURCE RECORDS</p><h2>Latest NAV observations</h2></div><span className="muted">{nav.length} shown</span></div>
      <div className="table-wrap"><table><thead><tr><th>SCHEME</th><th>FUND HOUSE</th><th>NAV</th><th>NAV DATE</th><th>VERIFICATION</th></tr></thead><tbody>
        {nav.map((x,i)=><tr key={x.scheme_code+"-"+x.nav_date+"-"+i}><td><b>{x.scheme_name}</b><small>{x.scheme_code}</small></td><td>{x.fund_house||"—"}</td><td className="number">{x.nav}</td><td>{x.nav_date}</td><td><span className="state ready">{x.verification_status}</span></td></tr>)}
        {!nav.length&&<tr><td colSpan="5" className="empty">No NAV observations are available yet. Once the official AMFI ingestion runs successfully, verified source records will appear here.</td></tr>}
      </tbody></table></div>
    </section>
    <footer><span>© 2026 Fundscope Pro</span><span>Informational research tools · Not investment advice</span></footer>
  </main>
}
createRoot(document.getElementById("root")).render(<App/>);
