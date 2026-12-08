"""عقود API — الطبقة المشتركة بين الخدمات والواجهة.

لماذا طبقة منفصلة عن `fe_engine`:
  - `fe_engine` لا يعرف HTTP. عقود النقل قرار واجهة، لا قرار حسابي.
  - الواجهة (Tauri/TS) تُولّد أنواعها من هذه العقود، لا من كود المحرّك.
  - كسر العقد يظهر في مكان واحد، لا في كل خدمة.

كل عقد هنا `extra="forbid"`: حقل غير معروف في الطلب = خطأ صريح، لا تجاهل صامت.
حقل يُتجاهَل صامتاً يعني أن المستخدم أرسل «سعر» ولم يُحسب — أسوأ من رفض.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from fe_engine.inputs import (
    Capex,
    Financing,
    FinancialInputs,
    OpexFixed,
    OpexVariable,
    Revenue,
    TaxRegime,
)


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class CaseMeta(_Strict):
    """بيانات وصفية للحالة — لا تدخل الحساب، تدخل التقرير."""

    title: str = Field(min_length=1, max_length=200)
    sector: str = Field(min_length=1, max_length=80)
    wilaya: str = Field(min_length=1, max_length=80)
    city: str | None = Field(default=None, max_length=80)
    business_model: Literal["retail", "cafe", "services", "production", "marketplace"] = "retail"


# ── الاستخلاص من كلام المستخدم ─────────────────────────────────────────


class IntakeRequest(_Strict):
    """نصّ حرّ من المستخدم — لا أرقام مُمرَّرة مباشرة.

    `text` هو المصدر الوحيد. لا يوجد حقل `hints` ولا `assumed_values`:
    أي رقم لا يوجد حرفياً في `text` سيُرفض بـ 422، لا يُكمَل افتراضاً.
    """

    text: str = Field(min_length=1, max_length=8000)


class ExtractedValue(_Strict):
    """رقم واحد مستخلَص، مع اقتباسه. `field=None` يعني: يحتاج إسناداً.

    `start`/`end` تسمح للواجهة بتظليل النصّ الأصلي الذي جاء منه الرقم —
    المستخدم يرى بعينه ما قرأه النظام، لا يثق برقم مجرَّد.
    """

    value: Decimal
    quote: str
    start: int
    end: int
    field: str | None
    label_ar: str
    is_plausible: bool


class IntakeConflict(_Strict):
    """حقل واحد استُخرج له أكثر من رقم مختلف.

    هذا ليس تفصيلاً: «سعر القهوة 80 دج وسعر العصير 120 دج» يُنتج قيمتين
    للحقل نفسه. الواجهة التي تأخذ الأخيرة تُغيّر النتيجة بلا أن يقول
    المستخدم شيئاً. الإعلان الصريح أرخص من صمت يُنتج رقماً خاطئاً.
    """

    field: str
    label_ar: str
    values: list[Decimal]
    quotes: list[str]


class IntakeResponse(_Strict):
    """نتيجة الاستخلاص. كل قيمة فيها مُتحقَّق منها بالاقتباس."""

    values: list[ExtractedValue]
    covered_fields: list[str]
    missing_fields: list[str]
    conflicts: list[IntakeConflict] = Field(default_factory=list)
    note_ar: str


class ComputeRequest(_Strict):
    """طلب حساب جدوى — المدخلات المالية + البيانات الوصفية."""

    case: CaseMeta
    inputs: FinancialInputs
    use_country_pack_tax: bool = Field(
        default=True,
        description=(
            "استخدم معدّلات الضرائب من الحزمة القطرية بدل قيم الطلب. "
            "False يسمح بتجاوز صريح للتشخيص — ولا يُستخدم في الإنتاج."
        ),
    )
    # حقائق ضريبية عن المستخدم — تُمرَّر للحزمة، لا تُخمَّن.
    activity_kind: str | None = Field(
        default=None,
        max_length=40,
        description=(
            "نوع النشاط (مفتاح في activity_kinds). يحدّد معدّل IFU و IBS، "
            "وهل النشاط مؤهّل لـIFU أصلاً. نشاط مستثنى ⇒ النظام الحقيقي إجبارياً. "
            "None ⇒ يؤخذ من `inputs.tax.activity_kind`."
        ),
    )
    vat_registered: bool | None = Field(
        default=None,
        description="مسجّل في TVA؟ None ⇒ من `inputs.tax`.",
    )
    amounts_are: Literal["TTC", "HT"] | None = Field(
        default=None,
        description=(
            "هل المبالغ المُدخلة شاملة TVA؟ يشمل سعر البيع وكل تكاليف الوحدة "
            "(مواد، تغليف، توصيل) — تُحوَّل معاً بقاعدة واحدة. None ⇒ من `inputs.tax`."
        ),
    )
    tax_exemption_months: int | None = Field(
        default=None,
        ge=0,
        le=120,
        description=(
            "أشهر الإعفاء الضريبي (ANADE 36، منطقة ترقية 72، +24 عن 3 وظائف). "
            "الحد الأدنى يبقى مستحقاً أثناءه. None ⇒ من `inputs.tax`."
        ),
    )
    with_scenarios: bool = False
    with_monte_carlo: bool = False
    with_sensitivity: bool = False

    # حدود صارمة: طلب يطلب آلاف التكرارات على محرّك 23 مللي/تكرار = حجب خدمة.
    # السقف 2000 (≈46 ثانية) لا 100,000.
    monte_carlo_iterations: int = Field(default=500, ge=50, le=2_000)
    monte_carlo_seed: int = Field(default=42, ge=0, le=2**63 - 1)
    monte_carlo_price_range_pct: Decimal = Field(default=Decimal("0.15"), ge=0, le=Decimal("1"))
    monte_carlo_demand_range_pct: Decimal = Field(default=Decimal("0.30"), ge=0, le=Decimal("1"))
    monte_carlo_cost_range_pct: Decimal = Field(default=Decimal("0.15"), ge=0, le=Decimal("1"))


class WarningOut(_Strict):
    """تحذير مبني — لماذا لا نصّ حرّ قائمة؟

    تحذير نصّي واحد لا يمكن للواجهة ترجمته ولا ترتيبه ولا ربطه بحقل.
    """

    code: str
    severity: Literal["info", "caution", "critical"]
    message_ar: str
    field: str | None = None


class SensitivityOut(_Strict):
    variable: str
    label_ar: str
    npv_low: Decimal
    npv_high: Decimal
    impact: Decimal
    swing_pct: Decimal
    delta_pct: Decimal = Decimal("0.20")


class MonthlyRowOut(_Strict):
    """صفّ شهري — العقد الصريح لما كان `dict` غير مُعرَّف.

    لماذا عقد صريح: `list[dict]` في OpenAPI يصبح `Record<string, unknown>[]`
    في TypeScript. الواجهة تُلوّن الصفوف بالأخضر/الأحمر حسب `is_cash_negative`،
    وبلا نوع يبقى هذا التمييز غير مفحوص وقت البناء.
    """

    month: int
    units: Decimal
    price: Decimal
    revenue: Decimal
    cogs: Decimal
    opex: Decimal
    ebitda: Decimal
    depreciation: Decimal = Decimal("0")
    taxable_base: Decimal = Decimal("0")
    tax: Decimal
    vat_due: Decimal = Decimal("0")
    debt_service: Decimal
    owner_draw: Decimal = Decimal("0")
    net_cash_flow: Decimal
    cumulative_cash: Decimal
    is_cash_negative: bool
    social_employer: Decimal = Decimal("0")
    casnos: Decimal = Decimal("0")


class MonteCarloOut(_Strict):
    """توزيع سيناريوهات **المستخدم** — لا احتمال نجاح.

    `share_of_scenarios_positive` بدل `p_npv_positive`: الكلمة الأولى توحي
    باحتمال حقيقي، وهذه نسبة من سيناريوهات عرّفها المستخدم بمداه.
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
    price_range_pct: Decimal = Decimal("0")
    demand_range_pct: Decimal = Decimal("0")
    cost_range_pct: Decimal = Decimal("0")
    disclaimer_ar: str = Field(
        default=(
            "هذه النسب تقيس **فرضياتك أنت**: «إذا كان سعري بين كذا وكذا، "
            "وطلبي بين كذا وكذا — فكم سيناريو يخرج رابحاً». "
            "ليست احتمال نجاح المشروع، ولا تعرف شيئاً عن السوق."
        )
    )


class ScenarioOut(_Strict):
    name: Literal["pessimistic", "base", "optimistic"]
    npv: Decimal
    irr: Decimal | None
    payback_month: int | None
    first_cash_negative_month: int | None
    peak_funding_gap: Decimal
    dscr_min: Decimal | None
    demand_shift_pct: Decimal = Decimal("0")
    price_shift_pct: Decimal = Decimal("0")
    cost_shift_pct: Decimal = Decimal("0")


class StressOut(_Strict):
    """كم يمكن أن تنقص المبيعات قبل الخسارة — بديل «احتمال النجاح»."""

    bep_units: Decimal
    avg_units: Decimal
    tolerance_pct: Decimal | None
    verdict: Literal[
        "already_below_bep", "very_fragile", "fragile", "moderate", "robust",
        "insufficient_data",
    ]


class HeadlineOut(_Strict):
    """أرقام الصدارة — ما يراه المستخدم أولاً."""

    npv: Decimal
    irr: Decimal | None
    irr_note: str | None = None
    payback_month: int | None = None
    initial_capex: Decimal
    working_capital_need: Decimal = Decimal("0")
    bep_units_month: Decimal
    bep_value_month: Decimal
    safety_margin_pct: Decimal = Decimal("0")
    stress: StressOut | None = None
    dscr_min: Decimal | None = None
    gross_margin_pct: Decimal
    runway_months: Decimal
    first_cash_negative_month: int | None = None
    peak_funding_gap: Decimal
    ifu_exit_year: int | None = None


class ComputeResponse(_Strict):
    schema_version: str
    engine_version: str
    inputs_hash: str
    country: str
    currency: str
    horizon_months: int
    discount_rate_annual: Decimal

    headline: HeadlineOut
    monthly: list[MonthlyRowOut]
    scenarios: list[ScenarioOut] = Field(default_factory=list)
    monte_carlo: MonteCarloOut | None = None
    sensitivity: list[SensitivityOut] = Field(default_factory=list)
    warnings: list[WarningOut] = Field(default_factory=list)

    # التحفّظات القطرية — ما لم يُتحقَّق من أرقام الحزمة.
    pack_version: str | None = None
    pending_verifications: list[str] = Field(default_factory=list)


class PackInfoOut(_Strict):
    code: str
    name_ar: str
    currency: str
    currency_symbol: str
    locale: str
    timezone: str
    day_count: str
    pack_version: str
    verified_at: str
    tax_rates: dict[str, str]
    contribution_rates: dict[str, dict[str, str]]
    pending_verifications: list[str]
    official_sources: list[dict[str, str]]


class HealthOut(_Strict):
    status: Literal["ok", "degraded"]
    engine_version: str
    packs: list[str]
    detail_ar: str = ""


__all__ = [
    "Capex",
    "Financing",
    "FinancialInputs",
    "OpexFixed",
    "OpexVariable",
    "Revenue",
    "TaxRegime",
    "WorkingCapital",
    "CaseMeta",
    "ComputeRequest",
    "ComputeResponse",
    "ExtractedValue",
    "HeadlineOut",
    "HealthOut",
    "IntakeConflict",
    "IntakeRequest",
    "IntakeResponse",
    "MonteCarloOut",
    "MonthlyRowOut",
    "PackInfoOut",
    "ScenarioOut",
    "SensitivityOut",
    "StressOut",
    "WarningOut",
]
