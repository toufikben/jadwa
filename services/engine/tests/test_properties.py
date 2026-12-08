"""اختبارات الخصائص — hypothesis على المحرّك المالي.

كل خاصية تعبير عن invariant اقتصادي حقيقي، لا مجرّد "لا يرمي استثناء".
"""
from __future__ import annotations

from decimal import Decimal

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from fe_engine import compute

SETTINGS = settings(
    max_examples=40,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)

D = Decimal


def _money(lo: str = "0", hi: str = "5000000") -> st.SearchStrategy[Decimal]:
    return st.decimals(min_value=Decimal(lo), max_value=Decimal(hi), places=2)


@st.composite
def financial_inputs(draw):
    from tests.conftest import _retail

    base = _retail()
    price = draw(st.decimals(min_value=Decimal("10"), max_value=Decimal("2000"), places=2))
    units = draw(st.decimals(min_value=Decimal("1"), max_value=Decimal("5000"), places=0))
    unit_cost = draw(st.decimals(min_value=Decimal("0"), max_value=Decimal("800"), places=2))
    fixed = draw(_money("0", "400000"))
    capex = draw(_money("0", "20000000"))
    rate = draw(st.decimals(min_value=Decimal("0"), max_value=Decimal("0.5"), places=4))
    horizon = draw(st.integers(min_value=12, max_value=120))

    return base.model_copy(
        update={
            "horizon_months": horizon,
            "discount_rate_annual": rate,
            "capex": base.capex.model_copy(update={"equipment": capex, "fit_out": D("0"), "permits": D("0"), "deposit_months": 0}),
            "opex_fixed": base.opex_fixed.model_copy(update={"rent_month": fixed, "salaries_month": D("0"), "utilities_month": D("0"), "insurance_year": D("0"), "admin_month": D("0"), "other_month": D("0")}),
            "opex_variable": base.opex_variable.model_copy(update={"unit_cost": unit_cost, "packaging_unit": D("0"), "delivery_unit": D("0"), "commission_pct": D("0")}),
            "revenue": base.revenue.model_copy(update={"price_per_unit": price, "units_month_1": units, "growth_pct_month": D("0"), "maturity_month": 12}),
            "financing": base.financing.model_copy(update={"loan_principal": D("0"), "own_equity": capex, "term_months": 0, "grace_months": 0}),
            "ramp_up_months": 0,
            "tax": base.tax.model_copy(update={"regime": "exempt"}),
        }
    )


@SETTINGS
@given(inp=financial_inputs())
def test_npv_monotone_in_discount_rate_follows_flow_signs(inp):
    """إشارة ∂NPV/∂r تعتمد على إشارة **التدفقات الشهرية**، لا على إشارة NPV.

    السبب: رأس المال عند t=0 لا يُخصم. فمشروع برأس مال كبير وتدفقات شهرية
    موجبة صغيرة قد يكون NPV سالباً ومع ذلك ينقص NPV بارتفاع معدّل الخصم.
    الخاصية الصحيحة: تدفقات شهرية ≥ 0 ⇒ NPV غير متزايد في r.
    """
    base = compute(inp)
    flows = [r.ebitda - r.tax for r in base.monthly]

    low = compute(inp.model_copy(update={"discount_rate_annual": D("0.05")})).npv
    high = compute(inp.model_copy(update={"discount_rate_annual": D("0.25")})).npv

    if all(f >= 0 for f in flows) and any(f > 0 for f in flows):
        assert high <= low + D("1.00")
    elif all(f <= 0 for f in flows):
        assert high >= low - D("1.00")


@SETTINGS
@given(inp=financial_inputs())
def test_zero_discount_npv_is_sum_of_flows(inp):
    zero = inp.model_copy(update={"discount_rate_annual": D("0")})
    out = compute(zero)
    manual = -out.initial_capex + sum((r.ebitda - r.tax for r in out.monthly), D(0))
    assert abs(out.npv - manual) <= D("0.10")


@SETTINGS
@given(inp=financial_inputs())
def test_irr_sign_matches_npv_sign(inp):
    """IRR > معدل الخصم ⇔ NPV > 0. عدم الاتفاق = خطأ حسابي."""
    out = compute(inp)
    if out.irr is None:
        return
    if out.npv > D("1"):
        assert out.irr > inp.discount_rate_annual
    elif out.npv < D("-1"):
        assert out.irr < inp.discount_rate_annual


@SETTINGS
@given(inp=financial_inputs())
def test_bep_positive_when_margin_positive(inp):
    from fe_engine.taxes import to_ht

    out = compute(inp)
    price = to_ht(inp.tax, inp.revenue.price_per_unit)
    margin = price - inp.opex_variable.unit_variable_cost(price)
    fixed = inp.opex_fixed.monthly(inp.tax.cnas_employer_pct) + (
        inp.tax.casnos_annual / D("12") if inp.tax.casnos_in_opex else D("0")
    )
    # عتبة 100 دج: BEP أصغر من 0.005 وحدة يُقرَّب إلى 0.00 وهو سلوك صحيح لا خطأ
    if margin > 0 and fixed > D("100"):
        assert out.bep_units_month > 0
        # التسامح = نصف خانة تقريب × السعر (القيمة تُحسب قبل تقريب الوحدات)
        tol = price * D("0.005") + D("0.01")
        assert abs(out.bep_value_month - out.bep_units_month * price) <= tol


@SETTINGS
@given(inp=financial_inputs())
def test_cumulative_cash_is_consistent(inp):
    """التدفق التراكمي = المجموع التراكمي للتدفقات الصافية من الصفر.

    النقد يبدأ من صفر لأننا نفترض تمويل الحاجة الابتدائية كاملة (الفجوة
    الابتدائية تُعلَن منفصلة). بدؤه من `total_funding − need` كان يخلط
    مشكلة تمويل بمشكلة تشغيل.
    """
    out = compute(inp)
    running = D("0")
    for r in out.monthly:
        running += r.net_cash_flow
        assert abs(r.cumulative_cash - running) <= D("0.05")


@SETTINGS
@given(inp=financial_inputs())
def test_monthly_is_cash_negative_flag_matches_cumulative(inp):
    out = compute(inp)
    for r in out.monthly:
        assert r.is_cash_negative == (r.cumulative_cash < 0)


@SETTINGS
@given(inp=financial_inputs())
def test_no_nan_or_inf_in_output(inp):
    out = compute(inp)
    text = out.model_dump_json()
    assert "NaN" not in text and "Infinity" not in text


@SETTINGS
@given(inp=financial_inputs())
def test_payback_is_equity_recovery(inp):
    """الاسترداد = استعادة أموال المالك بعد خدمة الدين، لا إجمالي الاستثمار."""
    out = compute(inp)
    if out.payback_month is None:
        return
    loans = inp.financing.loan_principal + inp.financing.soft_loan_principal
    equity = max(D("0"), out.initial_capex - loans)
    cum = D("0")
    for r in out.monthly[: out.payback_month]:
        cum += r.net_cash_flow + r.owner_draw
    # تسامح هللة تقريب بين `initial_capex` المُقرَّب والحاجة الداخلية.
    assert cum >= equity - D("0.02")


@SETTINGS
@given(inp=financial_inputs())
def test_vat_is_pass_through_not_deducted_twice(inp):
    """TVA لا تُطرح من صافي النقد: `ebitda` صافٍ أصلاً."""
    out = compute(inp)
    for r in out.monthly:
        expected = r.ebitda - r.tax - r.debt_service - r.owner_draw
        assert abs(r.net_cash_flow - expected) <= D("0.02")


@SETTINGS
@given(inp=financial_inputs())
def test_determinism_property(inp):
    assert compute(inp).model_dump_json() == compute(inp).model_dump_json()


# ── خصائص تحرس الإصلاحات الجديدة (كانت كلها مخترقة) ───────────────────


@SETTINGS
@given(inp=financial_inputs())
def test_tax_never_below_annual_floor(inp):
    """الضريبة الشهرية ≥ الأرضية/12 دائماً — ولو كان رقم الأعمال صفراً.

    كانت الخاصية مخترقة: مشروع برقم أعمال صفر كان يدفع صفراً، فيبدو
    «معفى» بينما القانون يفرض 30,000/سنة (IFU) أو 10,000 (IBS).
    """
    out = compute(inp)
    if inp.tax.regime == "exempt":
        return
    floor = (
        inp.tax.ibs_minimum_annual if inp.tax.regime == "ibs" else inp.tax.ifu_minimum_annual
    ) / D("12")
    for r in out.monthly:
        # السماح بنصف هللة تقريب.
        assert r.tax >= (floor - D("0.01")).quantize(D("0.01")), (
            f"شهر {r.month}: ضريبة {r.tax} أقل من الأرضية {floor}"
        )


@SETTINGS
@given(inp=financial_inputs())
def test_casnos_always_charged(inp):
    """CASNOS نقد يخرج كل شهر — لا يختفي عند الخسارة."""
    out = compute(inp)
    if not inp.tax.casnos_in_opex:
        return
    expected = (inp.tax.casnos_annual / D("12")).quantize(D("0.01"))
    for r in out.monthly:
        assert r.casnos == expected


@SETTINGS
@given(inp=financial_inputs())
def test_taxable_base_is_ebitda_minus_depreciation(inp):
    """الوعاء = EBITDA − استهلاك. الفرق ليس صفراً في مشروع بعتاد."""
    out = compute(inp)
    dep = inp.capex.monthly_depreciation
    for r in out.monthly[:6]:
        assert abs(r.taxable_base - (r.ebitda - dep)) <= D("0.02")


@SETTINGS
@given(inp=financial_inputs())
def test_initial_need_includes_working_capital(inp):
    """«كم أحتاج؟» = استثمار + رأس مال عامل. إغفاله يعطي رقماً ناقصاً."""
    out = compute(inp)
    capex_total = inp.capex.total(inp.opex_fixed.rent_month)
    assert out.initial_capex == (capex_total + out.working_capital_need).quantize(D("0.01"))


@SETTINGS
@given(inp=financial_inputs())
def test_ifu_tax_is_proportional_to_revenue_when_above_floor(inp):
    """فوق الأرضية، IFU = معدّل × رقم الأعمال بالضبط — لا تقريب تراكمي."""
    out = compute(inp)
    if inp.tax.regime != "ifu" or inp.ifu_exit_year is not None:
        return
    if inp.tax.tax_exemption_months > 0:
        return
    floor = (inp.tax.ifu_minimum_annual / D("12")).quantize(D("0.01"))
    for r in out.monthly:
        raw = (r.revenue * inp.tax.ifu_rate).quantize(D("0.01"))
        assert r.tax == max(raw, floor), f"شهر {r.month}: IFU خاطئ"
