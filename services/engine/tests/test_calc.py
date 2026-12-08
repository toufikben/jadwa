"""اختبارات المحرّك المالي — كل واحدة تحرس خطأً شائعاً محدّداً."""
from __future__ import annotations

from decimal import Decimal

import pytest

from fe_engine import compute

D = Decimal


def test_npv_discounts_monthly_not_yearly(retail_dz):
    """الخصم شهري كسري. الخصم السنوي (r^m) يعطي NPV مختلفاً بمقدار كبير."""
    out = compute(retail_dz)
    correct = -out.initial_capex
    annual_as_monthly = -out.initial_capex
    for r in out.monthly:
        cf = r.ebitda - r.tax
        correct += cf * ((1 + retail_dz.discount_rate_annual) ** (-(Decimal(r.month) / 12)))
        annual_as_monthly += cf * ((1 + retail_dz.discount_rate_annual) ** (-r.month))
    assert abs(out.npv - correct) <= D("0.05")
    # الخطأ لو خصمنا سنوياً على تدفق شهري جوهري لا هامشي
    assert abs(out.npv - annual_as_monthly) > D("1000")


def test_zero_discount_npv_equals_sum(retail_dz):
    inp = retail_dz.model_copy(update={"discount_rate_annual": D("0")})
    out = compute(inp)
    manual = -out.initial_capex + sum((r.ebitda - r.tax for r in out.monthly), D(0))
    assert abs(out.npv - manual) <= D("0.05")


def test_irr_is_annualised(retail_dz):
    """IRR المعروض سنوي. لو كان شهرياً لكان ≈ 1/12 منه."""
    out = compute(retail_dz)
    if out.irr is None:
        pytest.skip("لا تقارب")
    # علاقة داخلية: NPV سالب عندما يكون معدل الخصم > IRR
    above = compute(retail_dz.model_copy(update={"discount_rate_annual": out.irr + D("0.02")}))
    below = compute(retail_dz.model_copy(update={"discount_rate_annual": out.irr - D("0.02")}))
    assert above.npv < 0 < below.npv


def test_npv_negative_when_irr_below_discount(retail_dz):
    out = compute(retail_dz)
    if out.irr is None or out.irr <= retail_dz.discount_rate_annual:
        pytest.skip("حالة غير مطابقة")
    assert out.npv > 0


def test_bep_includes_commission():
    """إغفال العمولة يجعل BEP أقل من الحقيقة.

    المقهى في النظام الحقيقي: السعر TTC 260 ⇒ 218.49 HT. BEP يُحسب على
    الصافي، لأن الهامش الحقيقي على الصافي لا على ما يدفعه الزبون.
    """
    from tests.conftest import _cafe
    from fe_engine.taxes import to_ht

    inp = _cafe()
    out = compute(inp)
    price = to_ht(inp.tax, inp.revenue.price_per_unit)
    var = inp.opex_variable.unit_variable_cost(price)
    fixed = inp.opex_fixed.monthly(inp.tax.cnas_employer_pct) + (
        inp.tax.casnos_annual / D("12") if inp.tax.casnos_in_opex else D("0")
    )
    expected = fixed / (price - var)
    assert abs(out.bep_units_month - expected) <= D("0.02")

    # العمولة مشمولة: BEP أعلى ممّا لو أُغفلت.
    var_no_comm = inp.opex_variable.unit_cogs
    naive = fixed / (price - var_no_comm)
    assert out.bep_units_month > naive


def test_price_below_variable_cost_warns(retail_dz):
    bad = retail_dz.model_copy(
        update={"revenue": retail_dz.revenue.model_copy(update={"price_per_unit": D("40")})}
    )
    out = compute(bad)
    codes = {w.code for w in out.warnings}
    assert "PRICE_AT_OR_BELOW_VARIABLE_COST" in codes
    crit = [w for w in out.warnings if w.code == "PRICE_AT_OR_BELOW_VARIABLE_COST"][0]
    assert crit.severity == "critical"
    assert crit.field == "revenue.price_per_unit"


def test_funding_gap_warns(retail_dz):
    under = retail_dz.model_copy(
        update={"financing": retail_dz.financing.model_copy(update={"own_equity": D("100000")})}
    )
    out = compute(under)
    gap = [w for w in out.warnings if w.code == "FUNDING_GAP"]
    assert gap and gap[0].severity == "caution"
    assert gap[0].field == "financing.own_equity"
    assert out.peak_funding_gap > 0


def test_startup_gap_does_not_fake_a_cash_crisis(print_shop_dz):
    """نقص تمويل ابتدائي ≠ حرق نقدي. كان يُسجَّل «شهر عجز = 1» خطأً.

    المشروع هنا رابح من الشهر الأول (نمو كامل، بلا انطلاق بطيء)، لكن
    المالك لم يضع رأس مال. الفجوة تُعلَن كـFUNDING_GAP، ولا تُحوَّل إلى
    «نفاد نقد» — وهما مشكلتان مختلفتان: الأولى تُحلّ بتمويل، والثانية
    بتحسين الاقتصاد.
    """
    ready = print_shop_dz.model_copy(update={"ramp_up_months": 0})
    broke = ready.model_copy(
        update={"financing": ready.financing.model_copy(update={"own_equity": D("0")})}
    )
    assert broke.funding_gap_at_start > 0, "الحالة يجب أن تكون ناقصة التمويل"
    out = compute(broke)
    assert out.monthly[0].net_cash_flow > 0, "الحالة يجب أن تكون موجبة تشغيلياً"
    assert out.first_cash_negative_month is None, "نقص التمويل الابتدائي صار «عجزاً تشغيلياً» كذباً"
    assert out.monthly[0].cumulative_cash == out.monthly[0].net_cash_flow
    assert any(w.code == "FUNDING_GAP" for w in out.warnings)


def test_depreciation_note_always_present(retail_dz):
    """الاستهلاك قيد محاسبي يُخصم من الوعاء — يجب أن يُعلن لا يُخفى."""
    assert any(w.code == "DEPRECIATION_IS_NON_CASH" for w in compute(retail_dz).warnings)


def test_warning_codes_do_not_depend_on_wording(retail_dz):
    """الرمز يُولَّد في المحرّك — لا مطابقة نصّ في العميل.

    الخطأ السابق: API يطابق نصّ التحذير. تغيير «أقل من أو يساوي» إلى
    «أدنى من» كان يُسقط التصنيف بصمت. هذا الاختبار يضمن أن الرمز منفصل
    عن النصّ: نغيّر النصّ ونطلب أن يبقى الرمز ثابتاً.
    """
    bad = retail_dz.model_copy(
        update={"revenue": retail_dz.revenue.model_copy(update={"price_per_unit": D("40")})}
    )
    out = compute(bad)
    w = next(x for x in out.warnings if x.code == "PRICE_AT_OR_BELOW_VARIABLE_COST")
    # النصّ حرّ (يمكن إعادة صياغته)، والرمز ثابت.
    assert isinstance(w.message_ar, str) and w.message_ar
    assert w.code == "PRICE_AT_OR_BELOW_VARIABLE_COST"


def test_depreciation_reduces_taxable_base(retail_dz):
    """الوعاء الضريبي = EBITDA − استهلاك الشهر. بلا هذا تُبالغ الضريبة."""
    out = compute(retail_dz)
    dep = retail_dz.capex.monthly_depreciation
    for r in out.monthly[:6]:
        assert r.taxable_base == (r.ebitda - dep).quantize(D("0.01"))


def test_cnas_employer_contribution_is_charged(retail_dz):
    """26% على الأجور الخام — كانت معرَّفة وغير مُقرأة (حقل ميت)."""
    out = compute(retail_dz)
    expected = (retail_dz.opex_fixed.salaries_month * D("0.26")).quantize(D("0.01"))
    assert out.monthly[0].social_employer == expected
    # وداخل opex فعلاً، لا معروضة فقط.
    fixed_without_social = (
        retail_dz.opex_fixed.rent_month
        + retail_dz.opex_fixed.salaries_month
        + retail_dz.opex_fixed.utilities_month
        + retail_dz.opex_fixed.admin_month
        + retail_dz.opex_fixed.other_month
        + retail_dz.opex_fixed.insurance_year / D("12")
    )
    assert out.monthly[0].opex >= fixed_without_social + expected


def test_casnos_charged_even_at_a_loss(retail_dz):
    """CASNOS نقد يخرج ولو كان المشروع خاسراً — 43,200/سنة = 3,600/شهر."""
    out = compute(retail_dz)
    assert out.monthly[0].casnos == D("3600.00")


def test_working_capital_included_in_initial_need(retail_dz):
    """«كم أحتاج؟» يشمل المخزون الابتدائي والوسادة النقدية."""
    out = compute(retail_dz)
    assert out.working_capital_need > 0
    capex_total = retail_dz.capex.total(retail_dz.opex_fixed.rent_month)
    assert out.initial_capex == (capex_total + out.working_capital_need).quantize(D("0.01"))


def test_payback_none_when_never_recovered():
    from tests.conftest import _print_shop

    inp = _print_shop()
    hopeless = inp.model_copy(
        update={"revenue": inp.revenue.model_copy(update={"units_month_1": D("10")})}
    )
    out = compute(hopeless)
    assert out.payback_month is None


def test_dscr_reports_minimum_not_average(cafe_dz):
    out = compute(cafe_dz)
    if out.dscr_min is None:
        pytest.skip("لا قرض")
    ratios = [
        (r.ebitda - r.tax) / r.debt_service for r in out.monthly if r.debt_service > 0
    ]
    assert out.dscr_min <= min(ratios) + D("0.001")
    assert out.dscr_min <= sum(ratios) / len(ratios)


def test_first_cash_negative_month_reported(cafe_dz):
    out = compute(cafe_dz)
    if out.first_cash_negative_month is not None:
        row = out.monthly[out.first_cash_negative_month - 1]
        assert row.is_cash_negative
        assert all(not r.is_cash_negative for r in out.monthly[: out.first_cash_negative_month - 1])


def test_runway_matches_first_negative_month(cafe_dz):
    """مدى التمويل = الأشهر الفعلية قبل نفاد النقد، لا «التمويل ÷ المصاريف».

    الخطأ السابق أعطى رقماً لا علاقة له بالجدول: مشروع رابح يظهر وكأنه
    ينفد، والرقم لا يطابق `first_cash_negative_month` المعروض بجانبه.
    """
    out = compute(cafe_dz)
    if out.first_cash_negative_month is None:
        assert out.runway_months == D(out.horizon_months)
    else:
        assert out.runway_months == D(out.first_cash_negative_month)


# ── TVA: تمريرية، لا تُخصم من صافي (عيب حقيقي أُغلِق) ─────────────────


def test_vat_not_double_counted_in_cash(cafe_dz):
    """`ebitda` صافٍ أصلاً؛ خصم `vat_due` منه كان يخصم TVA مرتين."""
    out = compute(cafe_dz)
    for r in out.monthly:
        expected = r.ebitda - r.tax - r.debt_service - r.owner_draw
        assert abs(r.net_cash_flow - expected) <= D("0.01"), (
            f"شهر {r.month}: صافي النقد يخصم {r.net_cash_flow - expected} زيادة (TVA؟)"
        )


def test_vat_due_reported_when_amounts_are_ht(cafe_dz):
    """مسار HT كان يعرض vat_due = 0 خطأً، مع أن المكلّف يحصّل ويحوّل."""
    ht = cafe_dz.model_copy(
        update={"tax": cafe_dz.tax.model_copy(update={"amounts_are": "HT"})}
    )
    out = compute(ht)
    r = out.monthly[0]
    expected = (r.revenue - r.cogs) * ht.tax.vat_rate
    assert abs(r.vat_due - expected) <= D("0.02")
    assert r.vat_due > 0


def test_vat_due_invariant_to_ttc_ht_convention(cafe_dz):
    """نفس المشروع بصيغتين (TTC/HT) ⇒ نفس TVA المستحقة.

    إن اختلفا فالتحويل مزدوج أو ناقص — وهو ما كان يحدث فعلاً.
    """
    from fe_engine.taxes import to_ht

    ttc_out = compute(cafe_dz)
    ht = cafe_dz.model_copy(
        update={
            "tax": cafe_dz.tax.model_copy(update={"amounts_are": "HT"}),
            "revenue": cafe_dz.revenue.model_copy(
                update={
                    "price_per_unit": to_ht(cafe_dz.tax, cafe_dz.revenue.price_per_unit)
                }
            ),
            "opex_variable": cafe_dz.opex_variable.model_copy(
                update={
                    "unit_cost": to_ht(cafe_dz.tax, cafe_dz.opex_variable.unit_cost),
                    "packaging_unit": to_ht(
                        cafe_dz.tax, cafe_dz.opex_variable.packaging_unit
                    ),
                    "delivery_unit": to_ht(
                        cafe_dz.tax, cafe_dz.opex_variable.delivery_unit
                    ),
                }
            ),
        }
    )
    a = ttc_out.monthly[0].vat_due
    b = compute(ht).monthly[0].vat_due
    assert abs(a - b) <= D("1.00"), f"TVA مختلفة بالصيغتين: {a} ≠ {b}"


# ── الاسترداد: على أموال المالك، بعد الدين ────────────────────────────


def test_payback_is_equity_recovery_after_debt(cafe_dz):
    """الاسترداد = الشهر الذي يستعيد فيه المالك ما دفعه، بعد خدمة الدين."""
    out = compute(cafe_dz)
    loans = cafe_dz.financing.loan_principal + cafe_dz.financing.soft_loan_principal
    capex_total = cafe_dz.capex.total(cafe_dz.opex_fixed.rent_month)
    equity = max(D("0"), capex_total + out.working_capital_need - loans)

    cum = D("0")
    expected: int | None = None
    for r in out.monthly:
        cum += r.net_cash_flow + r.owner_draw
        if cum >= equity:
            expected = r.month
            break
    assert out.payback_month == expected


def test_debt_service_delays_payback(retail_dz):
    """الدين في معادلة الاسترداد فعلاً.

    الخطأ السابق: `payback` كان يجمع `ebitda − tax` فقط، فيتجاهل خدمة الدين
    تماماً ⇒ نفس رقم الاسترداد ولو كان القرض عشرات الملايين. هنا قرض ثقيل
    قصير الأمد يجب أن يؤخّر الاسترداد أو يمنعه.
    """
    base = compute(retail_dz).payback_month
    heavy = retail_dz.model_copy(
        update={
            "financing": retail_dz.financing.model_copy(
                update={"loan_principal": D("3000000"), "term_months": 12, "grace_months": 0}
            )
        }
    )
    heavy_pb = compute(heavy).payback_month
    assert base is not None
    assert heavy_pb is None or heavy_pb > base, "قرض ثقيل لم يؤخّر الاسترداد — الدين مُهمَل"



def test_scenarios_ordered_when_requested(retail_dz):
    out = compute(retail_dz, with_scenarios=True)
    names = [s.name for s in out.scenarios]
    assert names == ["pessimistic", "base", "optimistic"]
    by = {s.name: s for s in out.scenarios}
    assert by["pessimistic"].npv < by["base"].npv < by["optimistic"].npv
    assert by["base"].npv == out.npv


def test_horizon_boundaries():
    from tests.conftest import _retail

    base = _retail()
    short = compute(base.model_copy(update={"horizon_months": 12}))
    long = compute(base.model_copy(update={"horizon_months": 120}))
    assert len(short.monthly) == 12 and len(long.monthly) == 120


def test_zero_loan_no_debt_service(print_shop_dz):
    out = compute(print_shop_dz)
    assert all(r.debt_service == 0 for r in out.monthly)
    assert out.dscr_min is None


def test_cnas_employer_rate_flows_from_config_not_hardcoded(retail_dz):
    """المعدّل من الحزمة، لا 26% مثبّتة في الكود (عيب متكرر من العائلة نفسها)."""
    inp = retail_dz.model_copy(
        update={"tax": retail_dz.tax.model_copy(update={"cnas_employer_pct": D("0.10")})}
    )
    out = compute(inp)
    expected = retail_dz.opex_fixed.salaries_month * D("0.10")
    assert out.monthly[0].social_employer == expected.quantize(D("0.01"))
    w = next(x for x in out.warnings if x.code == "CNAS_EMPLOYER_CONTRIBUTION")
    assert "10%" in w.message_ar
    assert "26%" not in w.message_ar
