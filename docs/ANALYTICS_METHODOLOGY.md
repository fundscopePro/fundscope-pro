# Research analytics methodology contract

## Status
The current backend contains pure, unit-tested calculations in `app.analytics.total_return`. These functions are not exposed through public API routes and are not connected to production NAV data. They accept explicitly named total-return index observations, not raw NAV observations.

Methodology version: `fundscope-analytics-v1`.

## Input contract
- A fund series must represent a distribution-adjusted total-return index. Raw NAV is not a substitute where distributions or corporate actions affect investor return.
- Every point has an effective date and a finite, positive index value.
- Duplicate dates are rejected. Input points are sorted by effective date.
- Return-based calculations require simple periodic returns with explicit dates.
- Sharpe and beta require exact date alignment; the engine does not silently intersect or interpolate mismatched series.
- Annualisation requires an explicit `periods_per_year` convention chosen for the actual observation frequency.

## Implemented pure calculations
- **CAGR:** `(ending index / beginning index) ^ (365.25 / elapsed calendar days) - 1`.
- **Simple periodic return:** `index(t) / index(t-1) - 1`.
- **Rolling return:** `index(end) / index(start) - 1` over a fixed number of observation intervals. The window is not assumed to equal a calendar year.
- **Annualised volatility:** sample standard deviation of periodic simple returns multiplied by the square root of the explicitly supplied periods per year.
- **Sharpe ratio:** mean of date-aligned periodic excess returns divided by their sample standard deviation, multiplied by the square root of periods per year. Risk-free observations must be periodic returns on the exact same dates.
- **Beta:** sample covariance of fund and benchmark periodic returns divided by sample variance of benchmark returns, with exact date alignment.
- **Maximum drawdown:** minimum value of `index(t) / running_peak(t) - 1`.

## Important exclusions
- No calculation may use unadjusted NAV as a total-return proxy.
- No benchmark comparison may use a price-only index when the methodology requires TRI.
- No Sharpe result may be published without a documented, aligned risk-free series.
- No annualisation factor may be inferred from sparse or mixed-frequency observations.
- Missing observations are not interpolated.
- A successful calculation does not validate the underlying source data. Trust-state and freshness gates remain separate.
- SIF strategies may require different benchmark, frequency and risk assumptions; do not apply mutual-fund conventions blindly.

## Before API publication
1. Add licensed/official distribution-adjusted total-return inputs and corporate-action treatment.
2. Add benchmark TRI mapping and provenance.
3. Add a documented risk-free rate series and frequency conversion.
4. Add data coverage, gap, outlier and date-alignment checks.
5. Add known-answer regression fixtures reviewed independently.
6. Attach input window, data trust state, source lineage, annualisation convention and methodology version to every result.
7. Suppress results when any required input or quality gate is missing.
