"""مونت كارلو — قابل للتكرار، سريع، صادق التسمية، وفرضياته معلنة.

الحدّ الزمني هنا ليس تجميلاً: المحرّك 23 مللي/تكرار (قياس فعلي). أي إعادة
كتابة تُدخل نسخة ثانية من الحساب ستُبطئه أو تُخالف `calc.py` — والاختبار
المعرفي على الحجم يكشفها.
"""
from __future__ import annotations

import time
from decimal import Decimal

import pytest

from fe_engine.montecarlo import run_monte_carlo

D = Decimal


def test_same_seed_same_result(retail_dz):
    a = run_monte_carlo(retail_dz, iterations=200, seed=7)
    b = run_monte_carlo(retail_dz, iterations=200, seed=7)
    assert a.model_dump_json() == b.model_dump_json()


def test_different_seed_differs(retail_dz):
    a = run_monte_carlo(retail_dz, iterations=300, seed=1)
    b = run_monte_carlo(retail_dz, iterations=300, seed=2)
    assert a.npv_p50 != b.npv_p50


def test_percentiles_monotonic(retail_dz):
    r = run_monte_carlo(retail_dz, iterations=300, seed=3)
    assert r.npv_p5 <= r.npv_p25 <= r.npv_p50 <= r.npv_p75 <= r.npv_p95


def test_shares_in_unit_interval(retail_dz):
    r = run_monte_carlo(retail_dz, iterations=300, seed=4)
    assert 0 <= r.share_of_scenarios_positive <= 1
    assert 0 <= r.share_with_cash_shortfall <= 1


def test_histogram_counts_sum_to_iterations(retail_dz):
    r = run_monte_carlo(retail_dz, iterations=300, seed=5)
    assert sum(r.npv_histogram_counts) == 300


def test_disclaimer_forbids_reading_as_probability(retail_dz):
    """النصّ يجب أن ينفي «احتمال النجاح» صراحةً — لا مجرّد وجوده."""
    r = run_monte_carlo(retail_dz, iterations=50, seed=1)
    assert "ليست احتمال نجاح" in r.disclaimer_ar
    assert "فرضياتك أنت" in r.disclaimer_ar


def test_ranges_are_echoed_back(retail_dz):
    """المدى المطبَّق يُعاد في النتيجة — لا يبقى في رأس المستخدم فقط."""
    r = run_monte_carlo(
        retail_dz,
        iterations=50,
        seed=1,
        price_range_pct=D("0.22"),
        demand_range_pct=D("0.40"),
        cost_range_pct=D("0.11"),
    )
    assert r.price_range_pct == D("0.22")
    assert r.demand_range_pct == D("0.40")
    assert r.cost_range_pct == D("0.11")


def test_zero_range_gives_zero_spread(retail_dz):
    """مدى صفر ⇒ كل السيناريوهات متطابقة، والانحراف صفر."""
    r = run_monte_carlo(
        retail_dz,
        iterations=20,
        seed=1,
        price_range_pct=D("0"),
        demand_range_pct=D("0"),
        cost_range_pct=D("0"),
    )
    assert r.npv_p5 == r.npv_p95


def test_zero_cost_does_not_crash(retail_dz):
    """تكلفة صفر: `triangular(0,0,0)` يرفع في numpy — يجب ألا ينفجر."""
    inp = retail_dz.model_copy(
        update={
            "opex_variable": retail_dz.opex_variable.model_copy(
                update={"unit_cost": D("0"), "packaging_unit": D("0"),
                        "delivery_unit": D("0")}
            )
        }
    )
    r = run_monte_carlo(inp, iterations=20, seed=1)
    assert r.iterations == 20


def test_rejects_non_positive_iterations(retail_dz):
    with pytest.raises(ValueError):
        run_monte_carlo(retail_dz, iterations=0)


@pytest.mark.slow
def test_performance_500_under_15_seconds(retail_dz):
    """500 تكرار = الافتراضي. المقيس 4.6s؛ السقف 15s هامش على آلة أبطأ."""
    start = time.perf_counter()
    run_monte_carlo(retail_dz, iterations=500, seed=42)
    elapsed = time.perf_counter() - start
    assert elapsed < 15.0, f"مونت كارلو استغرق {elapsed:.2f}s — فوق السقف"
