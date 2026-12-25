import { useState } from "react";
import { FundCatalogue } from "./FundCatalogue";
import { TransparencyDashboard } from "./TransparencyDashboard";
import { FundCompare } from "./FundCompare";
import { ResearchLab } from "./ResearchLab";
import { LearnCenter } from "./LearnCenter";
import {
  Activity, ArrowUpRight, BarChart3, Bell, BookOpen, ChevronDown,
  CircleHelp, Database, FileText, Filter, Gauge, LayoutDashboard,
  Menu, Search, ShieldCheck, SlidersHorizontal, Sparkles, Wallet,
  X, Layers3
} from "lucide-react";

const navigation = [
  { label: "Overview", group: "WORKSPACE", icon: LayoutDashboard },
  { label: "Mutual Funds", group: "RESEARCH", icon: Layers3 },
  { label: "SIF Explorer", group: "RESEARCH", icon: Activity },
  { label: "Screener", group: "RESEARCH", icon: SlidersHorizontal },
  { label: "Compare", group: "RESEARCH", icon: BarChart3 },
  { label: "Research Lab", group: "RESEARCH", icon: Gauge },
  { label: "Data Transparency", group: "PLATFORM", icon: ShieldCheck },
  { label: "Learn", group: "PLATFORM", icon: BookOpen },
];

const descriptions: Record<string, string> = {
  "Mutual Funds": "Explore the Indian mutual fund universe with scheme identity, plan and option distinctions.",
  "SIF Explorer": "Discover specialised investment funds with official disclosures and sourced strategy context.",
  "Screener": "Filter schemes using only supported, quality-qualified and appropriately licensed fields.",
  "Compare": "Compare supported schemes across aligned periods, inputs and documented methodologies.",
  "Research Lab": "Review reproducible performance and risk methodologies, required inputs and data-readiness gates before numerical analytics are enabled.",
  "Data Transparency": "Understand data sources, freshness, quality states, methodology and known limitations.",
  "Learn": "Build your understanding of mutual funds, SIFs, risk measures and research terminology.",
};

function App() {
  const [active, setActive] = useState("Overview");
  const [globalQuery, setGlobalQuery] = useState("");
  const [menuOpen, setMenuOpen] = useState(false);
  const activeDescription = descriptions[active];

  const selectPage = (label: string) => {
    setActive(label);
    setMenuOpen(false);
  };

  return (
    <div className="app-shell">
      <aside className={`sidebar ${menuOpen ? "sidebar-open" : ""}`}>
        <div className="brand-row">
          <div className="brand-mark">F</div>
          <div className="brand-name">FUNDSCOPE <span>PRO</span><small>INDIA FUND INTELLIGENCE</small></div>
          <button className="icon-button mobile-close" aria-label="Close navigation" onClick={() => setMenuOpen(false)}><X size={18}/></button>
        </div>
        <div className="workspace-switch"><div className="workspace-avatar">P</div><div><strong>Public Workspace</strong><small>Research access</small></div><ChevronDown size={15}/></div>
        {["WORKSPACE", "RESEARCH", "PLATFORM"].map((group) => (
          <div className="nav-group" key={group}>
            <div className="nav-label">{group}</div>
            {navigation.filter(item => item.group === group).map(({label, icon: Icon}) => (
              <button key={label} className={`nav-item ${active === label ? "active" : ""}`} onClick={() => selectPage(label)}>
                <Icon size={17}/><span>{label}</span>{label === "Overview" && <i className="nav-dot"/>}
              </button>
            ))}
          </div>
        ))}
        <div className="sidebar-bottom">
          <div className="source-status"><span className="status-dot"/> <div><strong>Data connections</strong><small>Awaiting approved sources</small></div></div>
          <div className="sidebar-foot">FUND SCOPE PRO <span>V 1.0 · FOUNDATION</span></div>
        </div>
      </aside>

      {menuOpen && <button className="mobile-scrim" aria-label="Close menu" onClick={() => setMenuOpen(false)}/>}

      <div className="main-column">
        <header className="top-header">
          <button className="icon-button mobile-menu" aria-label="Open navigation" onClick={() => setMenuOpen(true)}><Menu size={19}/></button>
          <div className="breadcrumb">PLATFORM <span>/</span> {active.toUpperCase()}</div>
          <div className="header-actions">
            <form className="global-search" onSubmit={(event) => { event.preventDefault(); selectPage("Screener"); }}>
              <Search size={15}/>
              <input value={globalQuery} onChange={(event) => setGlobalQuery(event.target.value)} placeholder="Search schemes and identifiers" aria-label="Global scheme search"/>
              <button type="submit" aria-label="Run global search"><kbd>ENTER</kbd></button>
            </form>
            <button className="icon-button" aria-label="Help"><CircleHelp size={18}/></button>
            <button className="icon-button" aria-label="Notifications"><Bell size={18}/></button>
            <div className="profile-chip">GUEST <span>PUBLIC</span></div>
          </div>
        </header>

        <main className="content">
          <div className="page-topline"><div><div className="eyebrow">INDIA · MUTUAL FUNDS & SIF</div><h1>{active === "Overview" ? "Research overview" : active}</h1><p>{active === "Overview" ? "A clearer view of funds begins with trustworthy data." : activeDescription}</p></div><div className="asof-pill"><span/> FOUNDATION PREVIEW</div></div>

          {active === "Overview" ? (
            <>
              <section className="welcome-panel">
                <div className="welcome-copy"><div className="panel-kicker"><Sparkles size={14}/> BUILT AROUND EVIDENCE</div><h2>See the data.<br/><em>Understand the fund.</em></h2><p>Research Indian Mutual Funds and Specialised Investment Funds through transparent sources, traceable observations and reproducible analysis.</p><div className="welcome-actions"><button className="primary-action" onClick={() => selectPage("Mutual Funds")}>Explore research <ArrowUpRight size={15}/></button><button className="secondary-action" onClick={() => selectPage("Data Transparency")}>Data principles</button></div></div>
                <div className="welcome-art"><div className="orbit orbit-one"/><div className="orbit orbit-two"/><div className="orbit-core"><Database size={30}/><span>DATA FIRST</span></div><div className="orbit-tag tag-top">SOURCE TRACEABLE</div><div className="orbit-tag tag-bottom">METHODOLOGY LED</div></div>
              </section>

              <div className="section-heading"><div><span className="eyebrow">PLATFORM COVERAGE</span><h2>Research modules</h2></div><span className="muted-meta">Availability updates as integrations pass review</span></div>
              <section className="module-grid">
                {navigation.filter(item => ["Mutual Funds","SIF Explorer","Screener","Compare","Research Lab","Data Transparency"].includes(item.label)).map(({label,icon:Icon}) => (
                  <button className="module-card" key={label} onClick={() => selectPage(label)}>
                    <div className="module-icon"><Icon size={19}/></div><div className="module-title">{label}<ArrowUpRight size={14}/></div><p>{descriptions[label]}</p><div className="module-state"><span className="status-dot muted-dot"/> {["Mutual Funds", "SIF Explorer", "Data Transparency"].includes(label) ? "API CONNECTED · DATA PENDING" : label === "Screener" ? "METADATA FILTERS · ANALYTICS PENDING" : label === "Compare" ? "NAV ALIGNMENT · RETURNS PENDING" : label === "Research Lab" ? "METHODOLOGY READY · CALCULATIONS PENDING" : "IN DEVELOPMENT"}</div>
                  </button>
                ))}
              </section>

              <section className="integrity-panel"><div className="integrity-icon"><ShieldCheck size={20}/></div><div><span className="eyebrow">DATA INTEGRITY</span><h3>No sample financial figures. No invented performance.</h3><p>The research APIs are connected. Financial records will appear only after official ingestion, validation and the required approval gates. Unsupported metrics remain unavailable.</p></div><button className="text-action" onClick={() => selectPage("Data Transparency")}>How we verify data <ArrowUpRight size={14}/></button></section>
            </>
          ) : active === "Data Transparency" ? (
            <TransparencyDashboard />
          ) : active === "Learn" ? (
            <LearnCenter />
          ) : active === "Research Lab" ? (
            <ResearchLab />
          ) : active === "Compare" ? (
            <FundCompare />
          ) : active === "Screener" ? (
            <FundCatalogue key={active} enableFilters initialQuery={globalQuery} />
          ) : active === "Mutual Funds" || active === "SIF Explorer" ? (
            <FundCatalogue key={active} fundType={active === "SIF Explorer" ? "sif" : "mutual_fund"} />
          ) : (
            <section className="empty-workspace">
              <div className="empty-icon"><Database size={26}/></div>
              <div className="eyebrow">MODULE FOUNDATION</div>
              <h2>{active} is being prepared</h2>
              <p>{activeDescription}</p>
              <div className="availability-box"><span className="status-dot muted-dot"/><div><strong>Not connected yet</strong><small>This module will become available when its source, data, security and quality requirements are met.</small></div></div>
              <button className="secondary-action" onClick={() => selectPage("Overview")}>Back to overview</button>
            </section>
          )}

          <footer className="app-footer"><span>FUNDSCOPE PRO <b>·</b> RESEARCH & INFORMATION</span><span>Not investment advice</span><a href="https://github.com/fundscopePro/fundscope-pro" target="_blank" rel="noreferrer">SOURCE REPOSITORY <ArrowUpRight size={12}/></a></footer>
        </main>
      </div>
    </div>
  );
}

export default App;
