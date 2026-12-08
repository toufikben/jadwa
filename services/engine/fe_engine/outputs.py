"""مخرجات المحرّك المالي.

كل رقم هنا **مشتق** من مدخلات المستخدم، لا من معرفة سوقية.
لا يوجد حقل «احتمال النجاح» — ولا يمكن إضافته: لا نموذج يقيسه.
البديل الصادق: `StressTest` — رقم هشاشة محسوب.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class _Frozen(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class MonthlyRow(_Frozen):
    """صفّ شهر واحد.

    الحقول الحسّاسة للعرض:
      `revenue` صافي (HT) دائماً — للمقارنة العادلة بين نظام وآخر.
      `depreciation` قيد محاسبي لا نقد — موجود ليُرى ولا يُجمع ظنّاً.
      `social` و`casnos` مفصولان عن `opex`؟ لا: هما **داخل** `opex`،
      ومفصولان كحقلين للعرض فقط حتى يرى المستخدم أين تذهب نقوده.
    """

    month: int
    units: Decimal
    price: Decimal
    revenue: Decimal          # صافي (HT)
    cogs: Decimal
    opex: Decimal             # يشمل CNAS 26% و CASNOS
    ebitda: Decimal
    depreciation: Decimal     # قيد محاسبي — لا نقد
    taxable_base: Decimal     # ebitda − depreciation
    tax: Decimal
    vat_due: Decimal
    debt_service: Decimal
    owner_draw: Decimal
    net_cash_flow: Decimal
    cumulative_cash: Decimal
    is_cash_negative: bool

    # تفصيل للعرض فقط — مجموعها داخل `opex`.
    social_employer: Decimal = Decimal("0")
    casnos: Decimal = Decimal("0")


class DiscountRateRow(_Frozen):
    """NPV عند معدّل خصم معيّن، مع مصدره.

    لماذا صفوف لا رقم واحد: 12% السابق كان مُختلقاً. ثلاثة معدّلات موثّقة
    تُظهر للمستخدم أن الإجابة تعتمد على الاختيار — وهذا صدق لا تردّد.
    """

    key: str
    rate: Decimal
    npv: Decimal
    source_ar: str


class StressTest(_Frozen):
    """كم يمكن أن تنقص المبيعات قبل أن يصبح المشروع خاسراً.

    هذا بديل «احتمال النجاح»: حساب لا تنبؤ، قابل للتحقق غداً في الشارع.
    """

    bep_units: Decimal
    avg_units: Decimal
    tolerance_pct: Decimal | None
    verdict: Literal[
        "already_below_bep", "very_fragile", "fragile", "moderate", "robust",
        "insufficient_data",
    ]


class ScenarioResult(_Frozen):
    name: Literal["pessimistic", "base", "optimistic"]
    npv: Decimal
    irr: Decimal | None
    payback_month: int | None
    first_cash_negative_month: int | None
    peak_funding_gap: Decimal
    dscr_min: Decimal | None
    # الشدّة المطبَّقة فعلاً على هذا السيناريو — مُعلنة لا مخفيّة.
    demand_shift_pct: Decimal
    price_shift_pct: Decimal
    cost_shift_pct: Decimal


class MonteCarloResult(_Frozen):
    """توزيع نتائج مبني على **فرضيات المستخدم**، لا على توزيعات مُختلقة.

    `share_of_scenarios_positive` — الاسم مقصود:
    «p_...» توحي باحتمال حقيقي، وهذه ليست كذلك؛ هي نسبة من سيناريوهات
    **المستخدم نفسه** عرّفها بمدى سعره وطلبه.
    """

    iterations: int
    seed: int
    share_of_scenarios_positive: Decimal
    share_with_cash_shortfall: Decimal
    npv_p5: Decimal
    npv_p25: Decimal
    npv_p50: Decimal
    npv_p75: Decimal
    npv_p95: Decimal
    npv_histogram_edges: tuple[Decimal, ...] = ()
    npv_histogram_counts: tuple[int, ...] = ()
    # المدى الذي طُبِّق فعلاً — من المستخدم، ويُعرض له.
    price_range_pct: Decimal = Decimal("0")
    demand_range_pct: Decimal = Decimal("0")
    cost_range_pct: Decimal = Decimal("0")
    disclaimer_ar: str = (
        "هذه النسب تقيس **فرضياتك أنت**: «إذا كان سعري بين كذا وكذا، "
        "وطلبي بين كذا وكذا — فكم سيناريو يخرج رابحاً». "
        "ليست احتمال نجاح المشروع، ولا تعرف شيئاً عن السوق."
    )


class SensitivityRow(_Frozen):
    variable: str
    label_ar: str
    npv_low: Decimal
    npv_high: Decimal
    impact: Decimal
    swing_pct: Decimal
    delta_pct: Decimal = Decimal("0.20")


class EngineWarning(_Frozen):
    """تحذير بنيوي **برمز ثابت**، لا نصّ حرّ.

    ══ عيب حقيقي في الإصدار السابق ══
    المحرّك كان يُصدر نصوصاً حرّة، وخدمة API تصنّفها بمطابقة سلاسل
    (`_WARNING_RULES`). تغيير كلمة في صياغة تحذير كان يُسقط تصنيفه بصمت:
    التحذير يبقى معروضاً لكن بلا رمز ولا شدّة — فلا ترتيب ولا ربط بحقل
    ولا إمكانية ترجمة. والأسوأ: نمط «لا يُحسب استهلاك الأصول» لم يعد يطابق
    النصّ الحالي أصلاً، فكان التصنيف ميتاً بلا أن يلاحظ أحد.

    الآن الرمز يُولَّد حيث يُولَّد المعنى: في المحرّك. النصّ للعرض فقط.
    """

    code: str
    severity: Literal["info", "caution", "critical"]
    message_ar: str
    field: str | None = None


class FinancialOutputs(_Frozen):
    schema_version: str = "2.0.0"
    engine_version: str
    inputs_hash: str
    country: str
    currency: str
    horizon_months: int
    discount_rate_annual: Decimal

    npv: Decimal
    npv_by_rate: tuple[DiscountRateRow, ...] = ()
    irr: Decimal | None
    irr_note: str | None = None
    payback_month: int | None = None
    bep_units_month: Decimal
    bep_value_month: Decimal
    safety_margin_pct: Decimal = Decimal("0")
    stress: StressTest | None = None
    dscr_min: Decimal | None = None
    gross_margin_pct: Decimal
    runway_months: Decimal
    first_cash_negative_month: int | None = None
    peak_funding_gap: Decimal
    initial_capex: Decimal
    working_capital_need: Decimal = Decimal("0")

    # سنة الخروج من IFU إن حدث تجاوز السقف — None يعني بقي في IFU طوال الأفق.
    # يُعرض للمستخدم: «ستنتقل إلى النظام الحقيقي في السنة 3».
    ifu_exit_year: int | None = None

    monthly: tuple[MonthlyRow, ...] = ()
    scenarios: tuple[ScenarioResult, ...] = ()
    monte_carlo: MonteCarloResult | None = None
    sensitivity: tuple[SensitivityRow, ...] = ()

    warnings: tuple[EngineWarning, ...] = Field(default_factory=tuple)
