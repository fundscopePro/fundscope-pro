import { useMemo, useState } from "react";
import { BookOpen, GraduationCap, Search, ShieldAlert } from "lucide-react";

type Topic = {
  title: string;
  category: "FOUNDATIONS" | "PERFORMANCE" | "RISK" | "STRUCTURE";
  summary: string;
  explanation: string;
  watchOut: string;
  related: string[];
};

const topics: Topic[] = [
  {
    title: "What is NAV?",
    category: "FOUNDATIONS",
    summary: "The per-unit value of a fund's assets after liabilities.",
    explanation: "Net Asset Value is calculated by taking the value of a scheme's assets, subtracting liabilities and dividing by the number of outstanding units. A published NAV belongs to a particular scheme, plan, option and valuation date. NAV is a unit price, not a direct measure of how well a fund performed.",
    watchOut: "A lower NAV does not mean a fund is cheaper or better than another fund. Compare like-for-like total returns, risk and objectives instead.",
    related: ["Total return", "Growth and IDCW", "Scheme identity"],
  },
  {
    title: "NAV versus total return",
    category: "PERFORMANCE",
    summary: "Why a change in NAV alone may not represent an investor's full return.",
    explanation: "Total return accounts for both changes in investment value and distributions received, assuming a clearly stated reinvestment convention. When a scheme pays a distribution, its NAV may fall by a corresponding amount. A total-return series adjusts for those cash flows so periods can be compared more fairly.",
    watchOut: "Do not calculate investor performance from raw NAV alone when distributions or relevant corporate actions occurred. The adjustment methodology and source must be disclosed.",
    related: ["IDCW", "CAGR", "Benchmark TRI"],
  },
  {
    title: "Growth and IDCW options",
    category: "STRUCTURE",
    summary: "Two distribution treatments within a scheme option.",
    explanation: "Under a Growth option, gains generally remain invested in the scheme and are reflected in its NAV. Under an Income Distribution cum Capital Withdrawal (IDCW) option, the scheme may make distributions when declared. A distribution is not additional free return; the NAV typically adjusts after a payout.",
    watchOut: "A distribution rate is not the same as investment return. Tax treatment depends on current rules and the investor's circumstances.",
    related: ["NAV", "Total return", "Tax treatment"],
  },
  {
    title: "Direct and Regular plans",
    category: "STRUCTURE",
    summary: "Plans of the same scheme with different distribution arrangements and expenses.",
    explanation: "Direct plans are purchased without a distributor's commission being built into the plan's expense structure. Regular plans are purchased through a distributor and generally include distribution-related costs. Both plans invest in the same underlying scheme portfolio, but their expense ratios and NAV histories can differ.",
    watchOut: "Compare the same scheme, plan type, option and period. Do not compare a Direct Growth series with a Regular IDCW series as if they were identical.",
    related: ["TER", "Scheme identity", "Compounding"],
  },
  {
    title: "What is a benchmark TRI?",
    category: "PERFORMANCE",
    summary: "A Total Return Index includes index-level distributions as well as price movement.",
    explanation: "A benchmark helps put a fund's performance into context. A price index reflects changes in constituent prices, while a Total Return Index also reflects the reinvestment of index distributions under its methodology. Fund and benchmark periods, dates and return conventions should be aligned.",
    watchOut: "A price-only index is not interchangeable with a TRI. The correct benchmark and TRI variant must be documented for a meaningful comparison.",
    related: ["Total return", "Beta", "Rolling returns"],
  },
  {
    title: "CAGR",
    category: "PERFORMANCE",
    summary: "A compounded annual growth rate over a stated period.",
    explanation: "CAGR expresses the constant annual growth rate that would connect a starting value to an ending value over the elapsed period. It is useful for summarising multi-year growth, but it smooths away the path taken between the endpoints.",
    watchOut: "CAGR does not show volatility or interim losses. It needs a valid total-return series and accurate period boundaries; it should not be inferred from unadjusted NAV when distributions matter.",
    related: ["Rolling returns", "Volatility", "Maximum drawdown"],
  },
  {
    title: "Rolling returns",
    category: "PERFORMANCE",
    summary: "Returns measured repeatedly across moving windows.",
    explanation: "A rolling-return analysis calculates the return over a fixed window at many successive end dates. It can show how consistent or variable outcomes were across different starting points, rather than relying on one selected start date.",
    watchOut: "The window definition, observation frequency, missing periods and total-return treatment must be disclosed. A rolling return is not a forecast.",
    related: ["CAGR", "Total return", "Volatility"],
  },
  {
    title: "Volatility",
    category: "RISK",
    summary: "A measure of how widely periodic returns vary around their average.",
    explanation: "Volatility is commonly estimated using the standard deviation of periodic returns. Annualised volatility scales that estimate using a frequency convention, such as the number of observations expected per year. It describes variability, not the direction of returns.",
    watchOut: "Annualisation factors depend on observation frequency. Volatility does not capture every type of risk and can understate risk when data is sparse or stale.",
    related: ["Sharpe ratio", "Beta", "Maximum drawdown"],
  },
  {
    title: "Sharpe ratio",
    category: "RISK",
    summary: "Excess return relative to the variability of those excess returns.",
    explanation: "The Sharpe ratio compares a portfolio's return above a risk-free rate with the volatility of that excess return. It is sensitive to the chosen risk-free series, observation frequency, compounding convention and measurement window.",
    watchOut: "A Sharpe ratio is not meaningful without a documented, date-aligned risk-free rate and a consistent return series. It should not be used alone to rank funds.",
    related: ["Volatility", "Total return", "Risk-free rate"],
  },
  {
    title: "Beta",
    category: "RISK",
    summary: "How a fund's returns have moved in relation to a selected benchmark.",
    explanation: "Beta is commonly estimated as the covariance of fund and benchmark returns divided by the variance of benchmark returns. It describes historical sensitivity to the selected benchmark over a specific period.",
    watchOut: "Beta depends on benchmark choice, date alignment and the sample period. It is not a measure of total risk and does not guarantee future sensitivity.",
    related: ["Benchmark TRI", "Volatility", "Correlation"],
  },
  {
    title: "Maximum drawdown",
    category: "RISK",
    summary: "The largest peak-to-trough decline in a value series during a window.",
    explanation: "Drawdown measures the decline from a previous running peak. Maximum drawdown is the most negative such decline in the selected period. It helps describe the depth of historical losses before a new peak was reached.",
    watchOut: "Always state the observation window and whether recovery occurred. Drawdown from a short or incomplete history may not represent the full risk experience.",
    related: ["Volatility", "Rolling returns", "Total return"],
  },
  {
    title: "Expense ratio (TER)",
    category: "STRUCTURE",
    summary: "The scheme's recurring operating expenses expressed as a proportion of assets.",
    explanation: "The Total Expense Ratio represents recurring expenses charged to a scheme under applicable rules. These expenses affect the NAV and therefore the returns experienced by investors. The reported figure should have an effective date and source.",
    watchOut: "TER can change over time and may differ across plans. Do not assume a current TER applied throughout a historical period.",
    related: ["Direct and Regular plans", "NAV", "Compounding"],
  },
  {
    title: "Assets under management (AUM)",
    category: "FOUNDATIONS",
    summary: "The value of assets managed by a scheme or fund at a stated date.",
    explanation: "AUM is a size measure, not a performance measure. It can change because of market movements, investor flows and distributions. Meaningful comparisons require the same reporting basis and effective date.",
    watchOut: "A larger AUM does not automatically mean better performance, lower risk or suitability for a particular investor.",
    related: ["TER", "NAV", "Freshness"],
  },
  {
    title: "What is a SIF?",
    category: "STRUCTURE",
    summary: "A Specialised Investment Fund is a distinct SEBI-regulated investment product category.",
    explanation: "Specialised Investment Funds operate under a separate regulatory framework from conventional mutual funds and may use a wider range of investment strategies and structures. Their scheme documents describe strategy, risk, eligibility and other terms. The exact product and investor conditions must be checked against current official disclosures.",
    watchOut: "Do not assume mutual-fund risk labels, benchmarks, liquidity assumptions or eligibility rules apply identically to every SIF strategy.",
    related: ["Scheme documents", "Benchmark TRI", "Risk"],
  },
  {
    title: "Scheme identity: plan, option and identifier",
    category: "FOUNDATIONS",
    summary: "Why the exact scheme variant matters when searching or comparing data.",
    explanation: "A fund house may offer multiple schemes and each scheme may have Direct or Regular plans and Growth or IDCW options. Provider scheme codes and ISINs help distinguish these records. Identifier validity can change over time, so effective dates matter.",
    watchOut: "Matching only on a similar scheme name can join different plans or options. Verify provider code, identifier type, effective date and scheme metadata history.",
    related: ["Direct and Regular plans", "Growth and IDCW", "NAV"],
  },
];

const categories = ["ALL", "FOUNDATIONS", "PERFORMANCE", "RISK", "STRUCTURE"] as const;

export function LearnCenter() {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState<(typeof categories)[number]>("ALL");
  const [expanded, setExpanded] = useState<string | null>(null);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();
    return topics.filter((topic) => {
      const matchesCategory = category === "ALL" || topic.category === category;
      const matchesQuery = !term || [topic.title, topic.summary, topic.explanation, topic.watchOut, ...topic.related]
        .join(" ").toLowerCase().includes(term);
      return matchesCategory && matchesQuery;
    });
  }, [query, category]);

  return (
    <section className="learn-center">
      <div className="learn-hero">
        <div><div className="eyebrow">THE INVESTOR KNOWLEDGE DESK</div><h2>Understand the language of fund research.</h2><p>Clear, practical explanations of mutual fund and SIF concepts, performance measures and risk metrics. Learn what a number means—and what it cannot tell you.</p></div>
        <div className="learn-hero-mark"><GraduationCap size={27}/><span>LEARN · QUESTION · VERIFY</span></div>
      </div>

      <div className="learn-search-row">
        <label className="learn-search"><Search size={16}/><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search NAV, CAGR, risk, plan, SIF…" aria-label="Search learning topics"/></label>
        <span className="muted-meta">{filtered.length} TOPICS</span>
      </div>

      <div className="learn-categories" role="group" aria-label="Filter learning topics">
        {categories.map((item) => <button key={item} className={category === item ? "learn-category active" : "learn-category"} onClick={() => setCategory(item)}>{item}</button>)}
      </div>

      {filtered.length ? <div className="learn-topic-grid">
        {filtered.map((topic) => {
          const isOpen = expanded === topic.title;
          return <article className={`learn-topic-card ${isOpen ? "expanded" : ""}`} key={topic.title}>
            <button className="learn-topic-trigger" aria-expanded={isOpen} onClick={() => setExpanded(isOpen ? null : topic.title)}>
              <div className="learn-topic-meta"><span>{topic.category}</span><BookOpen size={15}/></div>
              <h3>{topic.title}</h3><p>{topic.summary}</p>
              <span className="learn-read-more">{isOpen ? "CLOSE EXPLANATION −" : "READ EXPLANATION +"}</span>
            </button>
            {isOpen && <div className="learn-topic-body">
              <p>{topic.explanation}</p>
              <div className="learn-watchout"><ShieldAlert size={15}/><div><strong>What to watch out for</strong><p>{topic.watchOut}</p></div></div>
              <div className="learn-related"><span>RELATED</span>{topic.related.map((item) => <button key={item} onClick={() => { setQuery(item); setCategory("ALL"); setExpanded(null); }}>{item}</button>)}</div>
            </div>}
          </article>;
        })}
      </div> : <div className="catalogue-message">No topics match that search. Try another term or category.</div>}

      <div className="learn-disclaimer"><ShieldAlert size={16}/><p>Educational information only—not investment, tax or legal advice. Product features, regulations, eligibility and tax rules can change. Check current official scheme documents and regulator publications before acting.</p></div>
    </section>
  );
}
