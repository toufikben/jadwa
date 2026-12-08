"""تحليل الحساسية — مخطط الإعصار.

لكل متغيّر: نحسب NPV عند −20% و +20% (قابل للتعديل)، والأثر = |الفرق|.
الترتيب الناتج يحدّد شريط الأثر في الواجهة، ويُستخدم لصياغة
"السعر يؤثر 4.6× أكثر من الإيجار" — رقم محسوب لا نصّ ثابت.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_EVEN

from fe_engine.inputs import FinancialInputs
from fe_engine.outputs import SensitivityRow

Q = Decimal("0.01")


def _q(x: Decimal) -> Decimal:
    """كمّي إلى هللتين مع تطبيع الصفر السالب (`-0.00` في JSON يبدو خطأً)."""
    q = x.quantize(Q, rounding=ROUND_HALF_EVEN)
    return Decimal("0.00") if q == 0 else q


def _npv_of(inp: FinancialInputs) -> Decimal:
    from fe_engine.calc import compute

    return compute(inp).npv


def _with(inp: FinancialInputs, **updates) -> FinancialInputs:
    return inp.model_copy(update=updates)


def _with_revenue(inp: FinancialInputs, **updates) -> FinancialInputs:
    return inp.model_copy(update={"revenue": inp.revenue.model_copy(update=updates)})


def _with_var(inp: FinancialInputs, **updates) -> FinancialInputs:
    return inp.model_copy(
        update={"opex_variable": inp.opex_variable.model_copy(update=updates)}
    )


def _with_fixed(inp: FinancialInputs, **updates) -> FinancialInputs:
    return inp.model_copy(update={"opex_fixed": inp.opex_fixed.model_copy(update=updates)})


def sensitivity_analysis(
    inp: FinancialInputs,
    delta: Decimal | None = None,
) -> list[SensitivityRow]:
    """يُعيد صفوفاً مرتّبة تنازلياً بالأثر.

    `delta` الافتراضي من المدخلات (`inp.sensitivity.delta_pct`)، لا ثابت
    ±20% مخفيّ في الكود. يُصدَّر مع كل صف حتى تعرض الواجهة الشدّة الحقيقية.
    """
    if delta is None:
        delta = inp.sensitivity.delta_pct
    base = _npv_of(inp)
    lo = Decimal(1) - delta
    hi = Decimal(1) + delta

    # (key, label_ar, بناء المدخلات عند معامل)
    def price(f: Decimal) -> FinancialInputs:
        return _with_revenue(inp, price_per_unit=inp.revenue.price_per_unit * f)

    def demand(f: Decimal) -> FinancialInputs:
        return _with_revenue(inp, units_month_1=inp.revenue.units_month_1 * f)

    def unit_cost(f: Decimal) -> FinancialInputs:
        return _with_var(
            inp,
            unit_cost=inp.opex_variable.unit_cost * f,
            packaging_unit=inp.opex_variable.packaging_unit * f,
            delivery_unit=inp.opex_variable.delivery_unit * f,
        )

    def rent(f: Decimal) -> FinancialInputs:
        return _with_fixed(inp, rent_month=inp.opex_fixed.rent_month * f)

    def salaries(f: Decimal) -> FinancialInputs:
        return _with_fixed(inp, salaries_month=inp.opex_fixed.salaries_month * f)

    def growth(f: Decimal) -> FinancialInputs:
        return _with_revenue(
            inp, growth_pct_month=inp.revenue.growth_pct_month * f
        )

    def discount(f: Decimal) -> FinancialInputs:
        return _with(inp, discount_rate_annual=inp.discount_rate_annual * f)

    candidates = [
        ("price_per_unit", "سعر البيع", price),
        ("units_month_1", "الطلب (وحدات/شهر)", demand),
        ("unit_cost", "تكلفة الوحدة", unit_cost),
        ("rent_month", "الإيجار", rent),
        ("salaries_month", "الأجور", salaries),
        ("growth_pct_month", "معدّل النمو", growth),
        ("discount_rate_annual", "معدّل الخصم", discount),
    ]

    rows: list[SensitivityRow] = []
    for key, label, builder in candidates:
        npv_low = _npv_of(builder(lo))
        npv_high = _npv_of(builder(hi))
        impact = abs(npv_high - npv_low)
        base_abs = abs(base) if base != 0 else Decimal(1)
        rows.append(
            SensitivityRow(
                variable=key,
                label_ar=label,
                npv_low=_q(npv_low),
                npv_high=_q(npv_high),
                impact=_q(impact),
                swing_pct=_q(impact / base_abs * 100),
                delta_pct=delta,
            )
        )

    rows.sort(key=lambda r: r.impact, reverse=True)
    return rows
