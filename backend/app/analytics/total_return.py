"""Pure calculations over validated total-return index observations.

These functions intentionally do not accept raw NAV as a proxy for total return.
Callers must supply distribution-adjusted fund total-return series and aligned
benchmark/risk-free returns where the metric requires them.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from math import isfinite, sqrt
from statistics import covariance, mean, stdev, variance
from typing import Sequence

from app.analytics import METHODOLOGY_VERSION


@dataclass(frozen=True)
class TotalReturnPoint:
    effective_date: date
    value: float


@dataclass(frozen=True)
class ReturnPoint:
    effective_date: date
    value: float


@dataclass(frozen=True)
class RollingReturn:
    start_date: date
    end_date: date
    value: float
    methodology_version: str = METHODOLOGY_VERSION


def _finite(value: float, label: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} must be numeric") from exc
    if not isfinite(number):
        raise ValueError(f"{label} must be finite")
    return number


def _validated_index(points: Sequence[TotalReturnPoint]) -> list[TotalReturnPoint]:
    if len(points) < 2:
        raise ValueError("At least two total-return index observations are required")
    ordered = sorted(points, key=lambda point: point.effective_date)
    seen: set[date] = set()
    for point in ordered:
        if point.effective_date in seen:
            raise ValueError(f"Duplicate effective date: {point.effective_date.isoformat()}")
        seen.add(point.effective_date)
        value = _finite(point.value, "Total-return index value")
        if value <= 0:
            raise ValueError("Total-return index values must be positive")
    return ordered


def _validated_returns(points: Sequence[ReturnPoint], label: str) -> list[ReturnPoint]:
    if len(points) < 2:
        raise ValueError(f"At least two {label} observations are required")
    ordered = sorted(points, key=lambda point: point.effective_date)
    seen: set[date] = set()
    for point in ordered:
        if point.effective_date in seen:
            raise ValueError(f"Duplicate {label} date: {point.effective_date.isoformat()}")
        seen.add(point.effective_date)
        value = _finite(point.value, f"{label} value")
        if value <= -1:
            raise ValueError(f"{label} simple returns must be greater than -100%")
    return ordered


def calculate_cagr(points: Sequence[TotalReturnPoint]) -> float:
    """Calculate calendar-day CAGR from a distribution-adjusted total-return index."""
    ordered = _validated_index(points)
    elapsed_days = (ordered[-1].effective_date - ordered[0].effective_date).days
    if elapsed_days <= 0:
        raise ValueError("CAGR requires a positive elapsed period")
    years = elapsed_days / 365.25
    first_value = _finite(ordered[0].value, "Starting total-return index")
    last_value = _finite(ordered[-1].value, "Ending total-return index")
    return (last_value / first_value) ** (1.0 / years) - 1.0


def calculate_simple_returns(points: Sequence[TotalReturnPoint]) -> list[ReturnPoint]:
    """Calculate consecutive simple returns from a total-return index."""
    ordered = _validated_index(points)
    returns: list[ReturnPoint] = []
    for previous, current in zip(ordered, ordered[1:]):
        previous_value = _finite(previous.value, "Previous total-return index")
        current_value = _finite(current.value, "Current total-return index")
        returns.append(ReturnPoint(
            effective_date=current.effective_date,
            value=(current_value / previous_value) - 1.0,
        ))
    return returns


def calculate_rolling_returns(
    points: Sequence[TotalReturnPoint],
    window_observations: int,
) -> list[RollingReturn]:
    """Calculate rolling returns over a fixed count of observation intervals."""
    ordered = _validated_index(points)
    if window_observations < 1:
        raise ValueError("window_observations must be at least 1")
    if window_observations >= len(ordered):
        raise ValueError("The rolling window must be shorter than the observation series")
    output: list[RollingReturn] = []
    for end_index in range(window_observations, len(ordered)):
        start = ordered[end_index - window_observations]
        end = ordered[end_index]
        start_value = _finite(start.value, "Starting total-return index")
        end_value = _finite(end.value, "Ending total-return index")
        output.append(RollingReturn(
            start_date=start.effective_date,
            end_date=end.effective_date,
            value=(end_value / start_value) - 1.0,
        ))
    return output


def calculate_annualised_volatility(
    periodic_returns: Sequence[float],
    periods_per_year: int,
) -> float:
    """Annualise sample standard deviation using an explicit frequency convention."""
    if periods_per_year <= 0:
        raise ValueError("periods_per_year must be positive")
    if len(periodic_returns) < 2:
        raise ValueError("At least two periodic returns are required")
    values = [_finite(value, "Periodic return") for value in periodic_returns]
    if any(value <= -1 for value in values):
        raise ValueError("Simple returns must be greater than -100%")
    return stdev(values) * sqrt(periods_per_year)


def calculate_sharpe_ratio(
    fund_returns: Sequence[ReturnPoint],
    risk_free_returns: Sequence[ReturnPoint],
    periods_per_year: int,
) -> float:
    """Annualised Sharpe ratio using exactly date-aligned periodic simple returns."""
    if periods_per_year <= 0:
        raise ValueError("periods_per_year must be positive")
    fund = _validated_returns(fund_returns, "Fund return")
    risk_free = _validated_returns(risk_free_returns, "Risk-free return")
    fund_by_date = {point.effective_date: point.value for point in fund}
    risk_free_by_date = {point.effective_date: point.value for point in risk_free}
    if fund_by_date.keys() != risk_free_by_date.keys():
        raise ValueError("Fund and risk-free return dates must match exactly")
    excess = [
        fund_by_date[day] - risk_free_by_date[day]
        for day in sorted(fund_by_date)
    ]
    excess_volatility = stdev(excess)
    if excess_volatility == 0:
        raise ValueError("Sharpe ratio is undefined when excess-return volatility is zero")
    return (mean(excess) / excess_volatility) * sqrt(periods_per_year)


def calculate_beta(
    fund_returns: Sequence[ReturnPoint],
    benchmark_returns: Sequence[ReturnPoint],
) -> float:
    """Calculate sample beta from exactly date-aligned fund and benchmark returns."""
    fund = _validated_returns(fund_returns, "Fund return")
    benchmark = _validated_returns(benchmark_returns, "Benchmark return")
    fund_by_date = {point.effective_date: point.value for point in fund}
    benchmark_by_date = {point.effective_date: point.value for point in benchmark}
    if fund_by_date.keys() != benchmark_by_date.keys():
        raise ValueError("Fund and benchmark return dates must match exactly")
    dates = sorted(fund_by_date)
    benchmark_values = [benchmark_by_date[day] for day in dates]
    benchmark_variance = variance(benchmark_values)
    if benchmark_variance == 0:
        raise ValueError("Beta is undefined when benchmark-return variance is zero")
    fund_values = [fund_by_date[day] for day in dates]
    return covariance(fund_values, benchmark_values) / benchmark_variance


def calculate_max_drawdown(points: Sequence[TotalReturnPoint]) -> float:
    """Return the most negative peak-to-trough drawdown from a total-return index."""
    ordered = _validated_index(points)
    running_peak = 0.0
    maximum_drawdown = 0.0
    for point in ordered:
        value = _finite(point.value, "Total-return index value")
        running_peak = max(running_peak, value)
        drawdown = (value / running_peak) - 1.0
        maximum_drawdown = min(maximum_drawdown, drawdown)
    return maximum_drawdown
