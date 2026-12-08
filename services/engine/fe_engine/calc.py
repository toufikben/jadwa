"""المحرّك الأساسي — حتمي 100%.

لا وقت، لا عشوائية، لا شبكة، لا LLM.
نفس FinancialInputs + نفس ENGINE_VERSION ⇒ نفس FinancialOutputs بايت ببايت.

══ قرارات حسابية مثبّتة (كل واحدة تحلّ خطأً شائعاً) ══
 1. NPV يُخصم شهرياً بـ (1+r)^(m/12) — لا ^m. الخصم السنوي على تدفق شهري
    يُنفخ NPV بمقدار سنة كاملة.
 2. IRR يُقرَّب إلى 6 مراجع عشرية — يمنع اختلافاً بين المنصّات.
 3. الإطفاء بفائدة مركبة، مع رسملة خلال الإمهال.
 4. BEP يشمل العمولة في التكلفة المتغيّرة.
 5. DSCR يُعرض الأدنى، لا المتوسط — المتوسط يُخفي شهر تعثّر.
 6. IFU على رقم الأعمال، IBS على الربح. لا خلط. والانتقال تدريجي لا رجعي.
 7. Decimal مع ROUND_HALF_EVEN — لا float.
 8. **الاهتلاك يُخصم من الوعاء الضريبي**، لا من التدفق النقدي.
 9. **CNAS 26% تُضاف للأجور الخام** داخل المصاريف الثابتة.
10. **CASNOS يُدفع ولو كان المشروع خاسراً** — نقد يخرج.
11. **رأس المال العامل جزء من الحاجة النقدية**، لا شيء منفصل عن Capex.
12. **الإيراد المعروض صافٍ (HT)** دائماً، وTVA المحصّلة تُحوَّل للخزينة.
    بلا هذا: مشروع TTC يبدو أربح 19% وهو ليس كذلك.
13. **TVA تمريرية**: تُعرض في `vat_due` ولا تُطرح من التدفق. طرحها من صافٍ
    (أي `ebitda` محسوب على الصافي) كان يخصمها مرتين — ~19% من التدفق شهرياً.
14. **NPV و IRR قبل خدمة الدين** (قيمة المشروع)، و**الاسترداد بعد الدين على
    أموال المالك**. الخلط بينهما كان يعطي استرداداً أسرع من الواقع ويُناقض
    عمود النقد التراكمي في نفس التقرير.
15. **التحذيرات برمز ثابت** (`EngineWarning`)، لا نصوص حرّة يطابقها العميل.
"""
from __future__ import annotations

import hashlib
import json
import math
from decimal import Decimal, getcontext, ROUND_HALF_EVEN
from functools import lru_cache

import pyxirr

from fe_engine.amortize import amortization_schedule
from fe_engine.inputs import FinancialInputs
from fe_engine.outputs import (
    DiscountRateRow,
    EngineWarning,
    FinancialOutputs,
    MonthlyRow,
    ScenarioResult,
    StressTest,
)
from fe_engine.taxes import monthly_tax, to_ht, year_of

getcontext().prec = 34

Q = Decimal("0.01")
ENGINE_VERSION = "2.0.0"

# ثلاثة معدّلات خصم بمصادر، بدل رقم واحد مُختلق.
# لماذا ثلاثة: NPV عند معدّل واحد يخفي أن الإجابة تعتمد على الاختيار.
# مستخدم يرى «موجب عند 2.5%، سالب عند 10%» يفهم الهشاشة فوراً.
DEFAULT_DISCOUNT_SCENARIOS: tuple[tuple[str, Decimal, str], ...] = (
    ("policy", Decimal("0.0250"), "معدّل التوجيه — بنك الجزائر، تعليمة 02-2026"),
    ("reference", Decimal("0.0574"), "الفائدة المرجعية متوسط/طويل الأجل — 2026-S2"),
    ("leasing", Decimal("0.1009"), "الإيجار التمويلي — 2026-S2"),
)


def _q(x: Decimal) -> Decimal:
    """كمّي إلى هللتين، مع تطبيع الصفر السالب.

    `Decimal("-0.001").quantize(Decimal("0.01"))` يُنتج `-0.00`. في JSON
    يصبح `-0.0` — رقم يبدو خطأً في التقرير، ويُربك أي مقارنة نصية.
    الصفر ليس له إشارة في المال.
    """
    return _norm_zero(x.quantize(Q, rounding=ROUND_HALF_EVEN))


def _q4(x: Decimal) -> Decimal:
    """كمّي إلى 4 مراتب — للنِسب (DSCR) التي لا تُقرَّب لهللتين."""
    return _norm_zero(x.quantize(Decimal("0.0001"), rounding=ROUND_HALF_EVEN))


def _norm_zero(x: Decimal) -> Decimal:
    """يُزيل إشارة الصفر فقط — لا يمسّ قيمة سالبة حقيقية، ولا يغيّر عدد المراتب.

    `-0.0121` قيمة مشروعة (DSCR سالب = لا تغطية). `-0.0000` ضجيج.
    `-0.00` في تقرير مالي يبدو خطأً ويُربك أي مقارنة نصية.
    """
    if x != 0 or not x.is_signed():
        return x
    # 1.scaleb(-2) = 0.01 — يحفظ عدد المراتب (0.00 لا 0، و0.0000 لا 0).
    # `Decimal(exponent * -1)` كان خطأً: يعطي 2 وهو الرقم اثنان لا 0.01،
    # فيُسقط الكمّي إلى مرتية الصفر ويحوّل 0.00 إلى 0.
    return Decimal(0).quantize(Decimal(1).scaleb(x.as_tuple().exponent))


def _canonical_json(inp: FinancialInputs) -> str:
    """JSON قانوني: مفاتيح مرتّبة، بلا مسافات، Decimal كسلسلة نصية."""
    return json.dumps(
        json.loads(inp.model_dump_json()),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )


def inputs_hash(inp: FinancialInputs) -> str:
    return hashlib.sha256(_canonical_json(inp).encode("utf-8")).hexdigest()


@lru_cache(maxsize=8192)
def _discount_factor(annual_rate: Decimal, month: int) -> Decimal:
    """(1+r)^(-m/12) — كسري، لا سنوي.

    `Decimal ** Decimal` غير صحيح (كسري) يمرّ عبر ln/exp: قياس فعلي ~0.3 مللي
    لكل نداء. في حساب واحد 3 معدّلات × 60 شهراً = 180 نداء ≈ 54 مللي، وفي
    مونت كارلو 500 تكرار يصبح 90,000 نداء — وهو وحده سبب بطء 70 مللي/تكرار.

    التخزين المؤقت صحيح هنا لأن الدالة **حتمية تماماً**: نفس (المعدّل، الشهر)
    يعطي نفس القيمة بايت ببايت. لا يغيّر أي رقم، بل يمنع إعادة حسابه.
    """
    if annual_rate == 0:
        return Decimal(1)
    exponent = Decimal(month) / Decimal(12)
    return (1 + annual_rate) ** (-exponent)


def _growth_units(inp: FinancialInputs, month: int) -> Decimal:
    """الوحدات في الشهر m.

    النمو يستمر حتى maturity_month ثم يتوقّف (الطلب يستقرّ).
    الموسمية تُطبَّق بمؤشّر الشهر داخل السنة (المشروع يبدأ في يناير).
    ramp-up خطّي في الأشهر الأولى.
    """
    rev = inp.revenue
    effective_month = min(month, rev.maturity_month)
    grown = rev.units_month_1 * (1 + rev.growth_pct_month) ** (effective_month - 1)

    season = rev.seasonality[(month - 1) % 12]

    if inp.ramp_up_months > 0 and month <= inp.ramp_up_months:
        ramp = Decimal(month) / Decimal(inp.ramp_up_months)
    else:
        ramp = Decimal(1)

    return grown * season * ramp


def _trailing_annual(revenue_history: list[Decimal], upto_month: int) -> Decimal:
    """رقم الأعمال السنوي المتحرّك — نافذة 12 شهراً منتهية بالشهر الحالي.

    لماذا لا نُصفّر عند m%12: التصفير يُقيّم ديسمبر على صفر، ويُفقد يناير
    الأشهرَ السابقة. السقف القانوني يُقاس على رقم أعمال سنوي، وهذا ما يفعله
    محاسب حقيقي عند التقدير الشهري.
    """
    window = revenue_history[max(0, upto_month - 12) : upto_month]
    return sum(window, Decimal(0))


def _capacity_warning(
    inp: FinancialInputs, ifu_exit_year: int | None = None
) -> list[EngineWarning]:
    """تحذيرات بنيوية — كل واحدة برمز ثابت يشير إلى خلل قابل للإصلاح.

    الرمز ثابت (إنجليزي كبير) لأن الواجهة تربط به: ترتيب، أيقونة، ترجمة،
    وربط بحقل. النصّ العربي للعرض فقط — تغييره لا يكسر أي تصنيف.

    الخطأ السابق: نصوص حرّة + مطابقة سلاسل في API. كان النمط
    «لا يُحسب استهلاك الأصول» لا يطابق النصّ الحالي أصلاً، فمات التصنيف
    بصمت. الآن الرمز يُولَّد حيث يُولَّد المعنى.
    """
    warnings: list[EngineWarning] = []
    price_ht = to_ht(inp.tax, inp.revenue.price_per_unit)
    if price_ht <= inp.opex_variable.unit_variable_cost(price_ht):
        warnings.append(
            EngineWarning(
                code="PRICE_AT_OR_BELOW_VARIABLE_COST",
                severity="critical",
                message_ar=(
                    "سعر البيع أقل من أو يساوي التكلفة المتغيّرة للوحدة. "
                    "كل وحدة تُبيعها تزيد الخسارة."
                ),
                field="revenue.price_per_unit",
            )
        )
    if inp.capex.subtotal <= 0:
        warnings.append(
            EngineWarning(
                code="ZERO_CAPEX",
                severity="critical",
                message_ar="رأس المال الابتدائي صفر — النموذج لا يعكس مشروعاً حقيقياً.",
                field="capex",
            )
        )

    gap = inp.funding_gap_at_start
    if gap > 0:
        warnings.append(
            EngineWarning(
                code="FUNDING_GAP",
                severity="caution",
                message_ar=(
                    f"التمويل المتاح أقل من الحاجة الابتدائية بـ {_q(gap):,} دج. "
                    "هذه فجوة تمويل ابتدائية — الحل تمويل إضافي، لا تحسين تشغيلي."
                ),
                field="financing.own_equity",
            )
        )

    if inp.tax.regime == "ibs" and not inp.tax.vat_registered:
        warnings.append(
            EngineWarning(
                code="REAL_REGIME_WITHOUT_VAT",
                severity="critical",
                message_ar=(
                    "النظام الحقيقي يُلزم بالتسجيل في TVA قانوناً. "
                    "الحساب الحالي بلا TVA — النتيجة متفائلة."
                ),
                field="tax.vat_registered",
            )
        )

    if (
        inp.tax.regime == "ifu"
        and inp.tax.tax_exemption_months == 0
        and (inp.tax.ifu_rate or Decimal(0)) == 0
    ):
        warnings.append(
            EngineWarning(
                code="IFU_RATE_ZERO",
                severity="critical",
                message_ar="معدّل IFU صفر بلا إعفاء معلن — ضريبة مستحقة لم تُحتسب على الأرجح.",
                field="tax.ifu_rate",
            )
        )

    if inp.opex_fixed.salaries_month > 0:
        social = inp.opex_fixed.employer_social_month(inp.tax.cnas_employer_pct)
        warnings.append(
            EngineWarning(
                code="CNAS_EMPLOYER_CONTRIBUTION",
                severity="info",
                message_ar=(
                    f"اشتراك CNAS على المشغّل: {_q(social):,} دج/شهر "
                    f"({_q(inp.tax.cnas_employer_pct * 100):,.0f}% من {_q(inp.opex_fixed.salaries_month):,}) — مُضمَّن في الحساب."
                ),
                field="opex_fixed.salaries_month",
            )
        )

    if inp.tax.casnos_in_opex:
        warnings.append(
            EngineWarning(
                code="CASNOS_CONTRIBUTION",
                severity="info",
                message_ar=(
                    f"اشتراك CASNOS: {_q(inp.tax.casnos_annual):,} دج/سنة "
                    f"({_q(inp.tax.casnos_annual / Decimal('12')):,} دج/شهر) — "
                    "يُدفع حتى لو كان المشروع خاسراً."
                ),
                field="tax.casnos_annual",
            )
        )

    if inp.tax.tax_exemption_months > 0:
        warnings.append(
            EngineWarning(
                code="TAX_EXEMPTION_APPLIED",
                severity="info",
                message_ar=(
                    f"إعفاء ضريبي: {inp.tax.tax_exemption_months} شهراً من تاريخ التشغيل. "
                    "الحد الأدنى يبقى مستحقاً أثناء الإعفاء."
                ),
                field="tax.tax_exemption_months",
            )
        )

    if ifu_exit_year is not None:
        warnings.append(
            EngineWarning(
                code="IFU_CEILING_EXCEEDED",
                severity="caution",
                message_ar=(
                    f"تجاوزت سقف IFU. تبقى في IFU حتى نهاية السنة {ifu_exit_year - 1}، "
                    f"ثم تنتقل إلى النظام الحقيقي (IBS على الربح) من السنة {ifu_exit_year}، "
                    "ولا رجوع إلى IFU بعدها."
                ),
                field="tax.ifu_ceiling",
            )
        )

    if inp.owner_draw_month > 0:
        warnings.append(
            EngineWarning(
                code="OWNER_DRAW_NOT_EXPENSE",
                severity="info",
                message_ar=(
                    f"سحب المالك: {_q(inp.owner_draw_month):,} دج/شهر — نقد يخرج من المشروع. "
                    "ليس مصروفاً ضريبياً، لكنه يؤثر في السيولة."
                ),
                field="owner_draw_month",
            )
        )

    if inp.capex.annual_depreciation > 0:
        warnings.append(
            EngineWarning(
                code="DEPRECIATION_IS_NON_CASH",
                severity="info",
                message_ar=(
                    f"الاستهلاك (الاهتلاك): {_q(inp.capex.annual_depreciation):,} دج/سنة "
                    "يُخصم من الوعاء الضريبي (قيد محاسبي، لا نقد يخرج)."
                ),
                field="capex",
            )
        )

    return warnings


def _build_monthly(
    inp: FinancialInputs,
    schedule: list[dict],
    soft_schedule: list[dict],
) -> tuple[list[MonthlyRow], Decimal, Decimal, int | None]:
    """يبني التدفق الشهري.

    يُعيد: (الصفوف، الحاجة النقدية الابتدائية، رأس المال العامل، سنة الخروج من IFU).
    """
    capex_total = inp.capex.total(inp.opex_fixed.rent_month)
    fixed_monthly = inp.opex_fixed.monthly(inp.tax.cnas_employer_pct)
    wc_need = inp.working_capital.needs(fixed_monthly)
    initial_need = capex_total + wc_need

    monthly_dep = inp.capex.monthly_depreciation
    casnos_month = (
        inp.tax.casnos_annual / Decimal("12") if inp.tax.casnos_in_opex else Decimal("0")
    )
    commission_pct = inp.opex_variable.commission_pct

    price_gross = inp.revenue.price_per_unit
    price_net = to_ht(inp.tax, price_gross)
    cogs_net_unit = to_ht(inp.tax, inp.opex_variable.unit_cogs)
    cogs_gross_unit = inp.opex_variable.unit_cogs

    rows: list[MonthlyRow] = []
    # النقد يبدأ من صفر: نفترض أن المالك موّل الحاجة الابتدائية كاملة.
    # الخطأ السابق: `total_funding − initial_need` ⇒ نقص التمويل الابتدائي
    # يُسجَّل كـ«أول شهر عجز = 1» و«مدى التمويل = شهر»، فيظهر مشروع رابح
    # (NPV موجب، استرداد واقعي) وكأنه على شفا الإفلاس لمجرّد أنه يحتاج
    # 287 ألف دج إضافية في اليوم الأول. الفجوة الابتدائية لها مكانها:
    # `FUNDING_GAP` + `peak_funding_gap`، لا تُخلَط بالحرق التشغيلي.
    cash = Decimal("0")
    revenue_history: list[Decimal] = []
    ifu_exit_year: int | None = None

    sched = {r["month"]: r for r in schedule}
    soft_sched = {r["month"]: r for r in soft_schedule}

    for m in range(1, inp.horizon_months + 1):
        units = _growth_units(inp, m)

        revenue_gross = units * price_gross
        revenue_net = units * price_net
        # TVA المحصّلة من الزبون — ليست إيراداً، تُحوَّل للخزينة.
        cogs_net = units * cogs_net_unit

        # ── TVA: حساب واحد صحيح للمدخلين TTC و HT ────────────────────
        # الخطأ السابق: `vat_due` كانت تُخصم من صافي النقد مع أن `ebitda`
        # محسوب أصلاً على الصافي ⇒ TVA تُخصم مرتين (خسارة ~19% من التدفق
        # لكل شهر في مشروع TTC). وكانت تبقى صفراً في مسار HT مع أن المكلّف
        # الحقيقي يحصّل TVA ويحوّلها فعلاً.
        #
        # TVA تمريرية: ما يُحصَّل من الزبون يُدفع للخزينة، وما يُدفع للمورّد
        # يُخصم. أثرها على صافي النقد الشهري صفر (فارق التوقيت مُهمَل عمداً
        # ومُعلَن). لذلك تُعرض في `vat_due` ولا تُطرح من التدفق.
        vat_applies = (
            inp.tax.regime != "ifu"
            and inp.tax.vat_registered
            and inp.tax.vat_rate > 0
        )
        if inp.tax.amounts_are == "TTC":
            vat_collected = revenue_gross - revenue_net
            vat_deductible = units * (cogs_gross_unit - cogs_net_unit)
        elif vat_applies:
            vat_collected = revenue_net * inp.tax.vat_rate
            vat_deductible = cogs_net * inp.tax.vat_rate
        else:
            vat_collected = Decimal("0")
            vat_deductible = Decimal("0")

        vat_due = max(Decimal("0"), vat_collected - vat_deductible)

        commission = revenue_net * commission_pct
        opex = fixed_monthly + commission
        ebitda = revenue_net - cogs_net - opex - casnos_month

        # الوعاء الضريبي = EBITDA − الاستهلاك. الاستهلاك لا يخرج نقداً.
        # نُقرّب EBITDA أوّلاً ثم نطرح: طرح قيمة غير مُقرَّبة (17,083.333)
        # من قيمة مُقرَّبة يُنتج هللة تقريب زائفة في كل شهر — وتظهر في
        # مقارنة `taxable_base` مع `ebitda − dep` التي يجريها المحاسب.
        taxable_base = _q(ebitda) - _q(monthly_dep)

        revenue_history.append(revenue_gross)
        trailing = _trailing_annual(revenue_history, m)

        tax, ifu_exit_year = monthly_tax(
            inp.tax,
            month=m,
            revenue_month=revenue_gross,
            pretax_profit_month=taxable_base,
            annual_revenue_trailing=trailing,
            ifu_exit_year=ifu_exit_year,
        )

        row = sched.get(m)
        soft_row = soft_sched.get(m)
        debt_service = (row["payment"] if row else Decimal("0")) + (
            soft_row["payment"] if soft_row else Decimal("0")
        )

        # TVA **لا** تُطرح: تمريرية (المحصّل = المدفوع + المحوَّل). طرحها من
        # صافي يعتمد على `ebitda` الصافي كان يخصمها مرتين.
        net = ebitda - tax - debt_service - inp.owner_draw_month
        cash += net

        rows.append(
            MonthlyRow(
                month=m,
                units=_q(units),
                price=_q(price_net),
                revenue=_q(revenue_net),
                cogs=_q(cogs_net),
                opex=_q(opex),
                ebitda=_q(ebitda),
                depreciation=_q(monthly_dep),
                taxable_base=_q(taxable_base),
                tax=_q(tax),
                vat_due=_q(vat_due),
                debt_service=_q(debt_service),
                owner_draw=_q(inp.owner_draw_month),
                net_cash_flow=_q(net),
                cumulative_cash=_q(cash),
                is_cash_negative=cash < 0,
                social_employer=_q(inp.opex_fixed.employer_social_month(inp.tax.cnas_employer_pct)),
                casnos=_q(casnos_month),
            )
        )

    return rows, initial_need, wc_need, ifu_exit_year


def compute(inp: FinancialInputs, *, with_scenarios: bool = False) -> FinancialOutputs:
    schedule = amortization_schedule(
        inp.financing.loan_principal,
        inp.financing.effective_bank_rate,
        inp.financing.term_months,
        inp.financing.grace_months,
        inp.financing.day_count,
    )
    soft_schedule = amortization_schedule(
        inp.financing.soft_loan_principal,
        inp.financing.soft_loan_annual_rate,
        inp.financing.soft_loan_term_months,
        inp.financing.soft_loan_grace_months,
        inp.financing.day_count,
    )

    rows, initial_need, wc_need, ifu_exit_year = _build_monthly(
        inp, schedule, soft_schedule
    )
    warnings = _capacity_warning(inp, ifu_exit_year)

    # ── NPV عند ثلاثة معدّلات ───────────────────────────────────────
    discount_rows: list[DiscountRateRow] = []
    npv_at_default = Decimal("0")
    seen_default = False
    for key, rate, source in DEFAULT_DISCOUNT_SCENARIOS:
        npv = -initial_need
        for r in rows:
            npv += (r.ebitda - r.tax) * _discount_factor(rate, r.month)
        npv = _q(npv)
        discount_rows.append(DiscountRateRow(key=key, rate=rate, npv=npv, source_ar=source))
        if rate == inp.discount_rate_annual:
            npv_at_default = npv
            seen_default = True

    if not seen_default:
        npv = -initial_need
        for r in rows:
            npv += (r.ebitda - r.tax) * _discount_factor(inp.discount_rate_annual, r.month)
        npv_at_default = _q(npv)

    # ── IRR ─────────────────────────────────────────────────────────
    # pyxirr.irr يُعيد المعدّل **لكل فترة** = شهري هنا. يُحوَّل إلى سنوي
    # لأن المستخدم يقارنه بمعدّل خصم سنوي. بدون التحويل، IRR شهري يُقرأ
    # كأنه سنوي = خطأ فادح في العرض.
    flows_f = [float(-initial_need)] + [float(r.ebitda - r.tax) for r in rows]
    irr_monthly: float | None
    try:
        # pyxirr.irr: guess وسيط **كلمي** فقط (توقيع المكتبة). استدعاؤه موضعياً
        # يرفع TypeError ويُخفي الفشل — وهذا ما حدث فعلاً وأُصلح هنا.
        irr_monthly = pyxirr.irr(flows_f, guess=0.1)
    except (pyxirr.InvalidPaymentsError, ValueError, ArithmeticError):
        irr_monthly = None

    irr: Decimal | None = None
    irr_note: str | None = None
    irr_code: str | None = None
    if irr_monthly is None or irr_monthly <= -1.0:
        irr_code = "IRR_NO_CONVERGENCE"
        irr_note = "لم يتقارب IRR — التدفقات لا تعبر الصفر. راجع رأس المال أو الأسعار."
    else:
        annual = (1.0 + irr_monthly) ** 12 - 1.0
        if not math.isfinite(annual):
            irr_code = "IRR_OUT_OF_RANGE"
            irr_note = "IRR خارج النطاق المعقول (تدفقات متطرّفة)."
        else:
            irr = Decimal(str(round(annual, 6)))

    if irr_code is not None and irr_note is not None:
        warnings.append(
            EngineWarning(
                code=irr_code,
                severity="caution",
                message_ar=irr_note,
                field="discount_rate_annual",
            )
        )

    # ── Payback — على أموال المالك، لا على إجمالي الاستثمار ─────────
    # الخطأ السابق: `cum` يبدأ بـ`−initial_need` ويجمع `ebitda − tax` فقط،
    # فيتجاهل خدمة الدين تماماً. النتيجة: مشروع بقرض كبير يُظهر استرداداً
    # أسرع من الواقع، ويُناقض عمود «النقد التراكمي» في الجدول (الذي يخصم
    # خدمة الدين). رقمان مختلفان لنفس الشيء في نفس التقرير.
    #
    # التعريف الصحيح: متى يعود للمالك ما دفعه من جيبه؟ المدفوع = الحاجة −
    # القروض (ما لا يموّله البنك). والتدفق المتاح للمالك = net_cash_flow مع
    # إعادة سحب المالك (هو عائد إليه، لا تكلفة على المشروع).
    loans = inp.financing.loan_principal + inp.financing.soft_loan_principal
    equity_invested = max(Decimal("0"), initial_need - loans)
    cum = Decimal("0")
    payback: int | None = None
    for r in rows:
        cum += r.net_cash_flow + r.owner_draw
        if payback is None and cum >= equity_invested:
            payback = r.month

    # ── BEP ────────────────────────────────────────────────────────
    price_ht = to_ht(inp.tax, inp.revenue.price_per_unit)
    unit_var = inp.opex_variable.unit_variable_cost(price_ht)
    contrib = price_ht - unit_var
    fixed_monthly = inp.opex_fixed.monthly(inp.tax.cnas_employer_pct) + (
        inp.tax.casnos_annual / Decimal("12") if inp.tax.casnos_in_opex else Decimal("0")
    )
    bep_units = fixed_monthly / contrib if contrib > 0 else Decimal("0")
    bep_value = bep_units * price_ht

    # هامش الأمان — الرقم الذي يُجيب «كيف نعرف أنه سينجح» بدقة.
    avg_units = sum((r.units for r in rows), Decimal(0)) / Decimal(len(rows) or 1)
    margin_pct = (
        ((avg_units - bep_units) / avg_units * 100) if avg_units > 0 else Decimal("0")
    )

    # ── DSCR (الأدنى، لا المتوسط) ──────────────────────────────────
    dscr_values: list[Decimal] = []
    for r in rows:
        if r.debt_service > 0:
            cfads = r.ebitda - r.tax
            dscr_values.append(cfads / r.debt_service)
    dscr_min = min(dscr_values) if dscr_values else None

    # ── هامش الربح الإجمالي (يشمل العمولة) ─────────────────────────
    total_rev = sum((r.revenue for r in rows), Decimal(0))
    total_cogs = sum((r.cogs for r in rows), Decimal(0))
    total_comm = sum((r.opex - fixed_monthly for r in rows), Decimal(0))
    gross_margin = (
        ((total_rev - total_cogs - total_comm) / total_rev * 100)
        if total_rev > 0
        else Decimal("0")
    )

    # ── السيولة ─────────────────────────────────────────────────────
    negatives = [r.month for r in rows if r.is_cash_negative]
    first_neg = negatives[0] if negatives else None
    peak_gap = max((-_q(r.cumulative_cash) for r in rows if r.cumulative_cash < 0),
                   default=Decimal("0"))

    # مدى تغطية التمويل = الأشهر الفعلية قبل نفاد النقد، لا «التمويل ÷ المصاريف».
    # الخطأ السابق: `total_funding / متوسط_opex` يتجاهل الإيراد تماماً، فيُظهر
    # مشروعاً رابحاً وكأنه على وشك النفاد. والرقم لا يطابق `first_cash_negative_month`
    # المعروض بجانبه في نفس الشاشة.
    runway = Decimal(first_neg) if first_neg is not None else Decimal(inp.horizon_months)

    # ── اختبار الإجهاد العكسي ──────────────────────────────────────
    stress = _stress_test(bep_units, avg_units)

    scenarios: tuple[ScenarioResult, ...] = ()
    if with_scenarios:
        from fe_engine.scenarios import run_scenarios

        scenarios = tuple(run_scenarios(inp))

    return FinancialOutputs(
        engine_version=ENGINE_VERSION,
        inputs_hash=inputs_hash(inp),
        country=inp.country,
        currency=inp.currency,
        horizon_months=inp.horizon_months,
        discount_rate_annual=inp.discount_rate_annual,
        npv=npv_at_default,
        npv_by_rate=tuple(discount_rows),
        irr=irr,
        irr_note=irr_note,
        payback_month=payback,
        bep_units_month=_q(bep_units),
        bep_value_month=_q(bep_value),
        safety_margin_pct=_q(margin_pct),
        stress=stress,
        # DSCR نسبة لا مبلغ: تقريبها لهللتين كان يمحو الفرق بين 0.0121 و0.01.
        dscr_min=_q4(dscr_min) if dscr_min is not None else None,
        gross_margin_pct=_q(gross_margin),
        runway_months=_q(runway),
        first_cash_negative_month=first_neg,
        peak_funding_gap=_q(peak_gap),
        initial_capex=_q(initial_need),
        working_capital_need=_q(wc_need),
        ifu_exit_year=ifu_exit_year,
        monthly=tuple(rows),
        scenarios=scenarios,
        warnings=tuple(warnings),
    )


def _stress_test(bep_units: Decimal, avg_units: Decimal) -> StressTest:
    """اختبار الإجهاد — الرقم الذي يمكن قوله بصدق بدل «احتمال النجاح».

    المنطق: كم يجب أن تنقص المبيعات (بالمئة) لتصل إلى نقطة التعادل؟
    مشروع يموت عند −18% هشّ؛ وآخر يموت عند −60% متين. هذا **حساب**
    لا تنبؤ، ولا يحتاج أي بيانات سوق — فقط فرضيات المستخدم نفسها.
    """
    if avg_units <= 0 or bep_units <= 0:
        return StressTest(
            bep_units=_q(bep_units),
            avg_units=_q(avg_units),
            tolerance_pct=None,
            verdict="insufficient_data",
        )

    tolerance = (avg_units - bep_units) / avg_units * 100

    if tolerance < 0:
        verdict = "already_below_bep"
    elif tolerance < Decimal("10"):
        verdict = "very_fragile"
    elif tolerance < Decimal("25"):
        verdict = "fragile"
    elif tolerance < Decimal("40"):
        verdict = "moderate"
    else:
        verdict = "robust"

    return StressTest(
        bep_units=_q(bep_units),
        avg_units=_q(avg_units),
        tolerance_pct=_q(tolerance),
        verdict=verdict,
    )


__all__ = [
    "DEFAULT_DISCOUNT_SCENARIOS",
    "ENGINE_VERSION",
    "compute",
    "inputs_hash",
    "year_of",
]
