"""تحليل الحساسية — الأثر محسوب لا مذكور."""
from __future__ import annotations

from decimal import Decimal

from fe_engine.sensitivity import sensitivity_analysis

D = Decimal


def test_returns_seven_variables(retail_dz):
    rows = sensitivity_analysis(retail_dz)
    assert len(rows) == 7
    keys = {r.variable for r in rows}
    assert {"price_per_unit", "units_month_1", "unit_cost", "rent_month"} <= keys


def test_sorted_descending_by_impact(retail_dz):
    rows = sensitivity_analysis(retail_dz)
    impacts = [r.impact for r in rows]
    assert impacts == sorted(impacts, reverse=True)


def test_impact_is_absolute_difference(retail_dz):
    for r in sensitivity_analysis(retail_dz):
        assert r.impact == abs(r.npv_high - r.npv_low)


def test_price_usually_dominates_rent(retail_dz):
    """فرضية تصميم: السعر يؤثر أكثر من الإيجار في هذا النموذج. تُقاس لا تُفترض."""
    rows = {r.variable: r for r in sensitivity_analysis(retail_dz)}
    assert rows["price_per_unit"].impact > rows["rent_month"].impact


def test_zero_delta_all_equal_base(retail_dz):
    rows = sensitivity_analysis(retail_dz, delta=D("0"))
    assert all(r.impact == 0 for r in rows)
