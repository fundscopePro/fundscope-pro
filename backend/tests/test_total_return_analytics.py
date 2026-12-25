from datetime import date
from math import isclose, sqrt

import pytest

from app.analytics.total_return import (
    ReturnPoint,
    TotalReturnPoint,
    calculate_annualised_volatility,
    calculate_beta,
    calculate_cagr,
    calculate_max_drawdown,
    calculate_rolling_returns,
    calculate_sharpe_ratio,
    calculate_simple_returns,
)


def total_points(*values):
    return [
        TotalReturnPoint(date(2025, 1, day), value)
        for day, value in enumerate(values, start=1)
    ]


def return_points(values, start_day=1):
    return [
        ReturnPoint(date(2025, 1, day), value)
        for day, value in enumerate(values, start=start_day)
    ]


def test_cagr_uses_actual_elapsed_calendar_days():
    points = [
        TotalReturnPoint(date(2023, 1, 1), 100.0),
        TotalReturnPoint(date(2025, 1, 1), 121.0),
    ]
    years = (points[-1].effective_date - points[0].effective_date).days / 365.25
    expected = (121.0 / 100.0) ** (1.0 / years) - 1.0
    assert isclose(calculate_cagr(points), expected, rel_tol=1e-12)


def test_simple_returns_are_derived_from_total_return_index():
    result = calculate_simple_returns(total_points(100.0, 110.0, 99.0))
    assert [point.value for point in result] == pytest.approx([0.10, -0.10])
    assert result[0].effective_date == date(2025, 1, 2)


def test_rolling_returns_use_exact_observation_windows():
    points = total_points(100.0, 110.0, 121.0, 100.0)
    result = calculate_rolling_returns(points, window_observations=2)
    assert [(item.start_date.day, item.end_date.day) for item in result] == [(1, 3), (2, 4)]
    assert [item.value for item in result] == pytest.approx([0.21, -1.0 / 11.0])


def test_annualised_volatility_uses_explicit_frequency_factor():
    values = [0.01, -0.01, 0.02, 0.00]
    assert isclose(
        calculate_annualised_volatility(values, periods_per_year=12),
        __import__("statistics").stdev(values) * sqrt(12),
        rel_tol=1e-12,
    )


def test_sharpe_requires_exact_date_alignment_and_uses_excess_returns():
    fund = return_points([0.02, 0.01, 0.03])
    risk_free = return_points([0.005, 0.005, 0.005])
    excess = [0.015, 0.005, 0.025]
    expected = (__import__("statistics").mean(excess) / __import__("statistics").stdev(excess)) * sqrt(12)
    assert isclose(calculate_sharpe_ratio(fund, risk_free, 12), expected, rel_tol=1e-12)

    misaligned = return_points([0.005, 0.005], start_day=2)
    with pytest.raises(ValueError, match="dates must match exactly"):
        calculate_sharpe_ratio(fund, misaligned, 12)


def test_beta_uses_aligned_sample_covariance_and_benchmark_variance():
    benchmark = return_points([-0.02, 0.00, 0.01, 0.03])
    fund = return_points([value * 2.0 + 0.01 for value in [-0.02, 0.00, 0.01, 0.03]])
    assert isclose(calculate_beta(fund, benchmark), 2.0, rel_tol=1e-12)


def test_max_drawdown_uses_running_peak():
    assert isclose(calculate_max_drawdown(total_points(100.0, 120.0, 90.0, 110.0)), -0.25)


def test_total_return_series_rejects_duplicate_dates_and_nonpositive_values():
    with pytest.raises(ValueError, match="Duplicate effective date"):
        calculate_cagr([
            TotalReturnPoint(date(2025, 1, 1), 100.0),
            TotalReturnPoint(date(2025, 1, 1), 101.0),
        ])
    with pytest.raises(ValueError, match="must be positive"):
        calculate_max_drawdown(total_points(100.0, 0.0))


def test_annualisation_and_beta_reject_invalid_inputs():
    with pytest.raises(ValueError, match="periods_per_year must be positive"):
        calculate_annualised_volatility([0.01, 0.02], 0)
    with pytest.raises(ValueError, match="benchmark-return variance is zero"):
        calculate_beta(return_points([0.01, 0.02, 0.03]), return_points([0.01, 0.01, 0.01]))
