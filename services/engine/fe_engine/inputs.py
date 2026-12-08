"""مدخلات المحرّك المالي — Pydantic v2.

كل حقل مالي Decimal لا float. هذا مقصود: float يتراكم خطأ 0.01 دج
عبر 60 شهراً، ويعطي نتائج غير قابلة لإعادة الإنتاج.

══ المبدأ الحاكم في هذا الملف ══
كل حقل هنا يمثّل قراراً اتخذه المستخدم أو تكلفة يدفعها فعلاً.
حقل لا يقرأه المحرّك = حقل ميت = خطر (المستخدم يظنّ أنه أثّر والنتيجة لم تتغيّر).
لذلك كل حقل هنا مذكور صراحةً في `calc.py` أو في `taxes.py`.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

DZD = Annotated[Decimal, Field(max_digits=16, decimal_places=2)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)


# ══ رأس المال ══════════════════════════════════════════════════════════


class Capex(_Strict):
    """الاستثمار الابتدائي. مدّة الصلاحية مطلوبة لأن الاستهلاك يغيّر الوعاء الضريبي."""

    equipment: DZD = Decimal("0")
    fit_out: DZD = Decimal("0")
    vehicles: DZD = Decimal("0")
    permits: DZD = Decimal("0")
    deposit_months: int = Field(default=0, ge=0, le=24)
    contingency_pct: Decimal = Field(default=Decimal("0.10"), ge=0, le=Decimal("0.5"))

    # مدّة الاهتلاك بالسنوات. خطّي. صفر = لا اهتلاك (أرض مثلاً).
    equipment_life_years: int = Field(default=5, ge=0, le=30)
    fit_out_life_years: int = Field(default=10, ge=0, le=40)
    vehicles_life_years: int = Field(default=5, ge=0, le=20)

    @property
    def subtotal(self) -> Decimal:
        return self.equipment + self.fit_out + self.vehicles + self.permits

    def total(self, rent_month: Decimal) -> Decimal:
        base = self.subtotal + rent_month * self.deposit_months
        return base * (1 + self.contingency_pct)

    @property
    def annual_depreciation(self) -> Decimal:
        """الاهتلاك الخطي السنوي — يُخصم من الربح الخاضع فقط، لا من التدفق.

        لماذا يهمّ: عتاد 1,500,000 على 5 سنوات = خصم 300,000/سنة.
        عند 26% ⇒ 78,000 دج وفورات سنوية = 390,000 على 5 سنوات.
        إغفاله يُبالغ في الضريبة ويجعل مقارنة IFU ضد IBS خاطئة.
        """
        dep = Decimal("0")
        if self.equipment_life_years > 0:
            dep += self.equipment / Decimal(self.equipment_life_years)
        if self.fit_out_life_years > 0:
            dep += self.fit_out / Decimal(self.fit_out_life_years)
        if self.vehicles_life_years > 0:
            dep += self.vehicles / Decimal(self.vehicles_life_years)
        # الرخص لا تُهتلك عادةً (أصول غير ملموسة بلا مدّة محدّدة هنا) — تُترك صفراً.
        return dep

    @property
    def monthly_depreciation(self) -> Decimal:
        return self.annual_depreciation / Decimal("12")


class WorkingCapital(_Strict):
    """رأس المال العامل — النقد الذي يُدفع **قبل** أول زبون.

    غيابه هو سبب فشل مشاريع تبدو مربحة: مخزون ابتدائي، إيجار مسبق،
    وذمم مدينة تُجمّد النقد 30-60 يوماً.
    """

    initial_stock: DZD = Decimal("0")
    receivable_days: int = Field(default=0, ge=0, le=180)
    payable_days: int = Field(default=0, ge=0, le=180)
    cash_buffer_months: int = Field(default=0, ge=0, le=12)

    def needs(self, monthly_opex: Decimal) -> Decimal:
        return self.initial_stock + monthly_opex * self.cash_buffer_months


# ══ التشغيل ════════════════════════════════════════════════════════════


class OpexFixed(_Strict):
    """المصاريف الثابتة الشهرية.

    `salaries_month` = **الأجر الخام فقط**. المحرّك يضيف 26% اشتراك مشغّل.
    تضمين الاشتراك هنا ثم إضافة 26% مجدّداً = مضاعفة خفية. الفصل صريح.
    """

    rent_month: DZD = Decimal("0")
    salaries_month: DZD = Decimal("0")
    utilities_month: DZD = Decimal("0")
    insurance_year: DZD = Decimal("0")
    admin_month: DZD = Decimal("0")
    other_month: DZD = Decimal("0")

    @property
    def monthly_without_social(self) -> Decimal:
        return (
            self.rent_month
            + self.salaries_month
            + self.utilities_month
            + self.admin_month
            + self.other_month
            + self.insurance_year / Decimal("12")
        )

    def monthly(self, cnas_employer_pct: Decimal) -> Decimal:
        """الإجمالي شامل اشتراك المشغّل (26%)."""
        social = self.salaries_month * cnas_employer_pct
        return self.monthly_without_social + social

    def employer_social_month(self, cnas_employer_pct: Decimal) -> Decimal:
        """للعرض في الواجهة: «أجور 90,000 + اشتراك 23,400».

        يأخذ المعدّل صراحةً (كما `monthly`) — المعدّل يُقرأ من الحزمة،
        ولا يُثبَّت 26% هنا، وإلا ظهرت في الجدول والواجهة قيمة تناقض
        الحساب الفعلي عند أي معدّل مخالف.
        """
        return self.salaries_month * cnas_employer_pct


class OpexVariable(_Strict):
    unit_cost: DZD = Decimal("0")
    packaging_unit: DZD = Decimal("0")
    delivery_unit: DZD = Decimal("0")
    commission_pct: Decimal = Field(default=Decimal("0"), ge=0, le=Decimal("0.5"))

    def unit_variable_cost(self, price_per_unit: Decimal) -> Decimal:
        """التكلفة المتغيّرة للوحدة — تشمل العمولة على السعر.

        إذا نُسيت العمولة، تُحسب نقطة التعادل أقل من الحقيقة.
        """
        return (
            self.unit_cost
            + self.packaging_unit
            + self.delivery_unit
            + price_per_unit * self.commission_pct
        )

    @property
    def unit_cogs(self) -> Decimal:
        """تكلفة البضاعة المباعة — بلا عمولة (العمولة بند مستقل)."""
        return self.unit_cost + self.packaging_unit + self.delivery_unit


class Revenue(_Strict):
    price_per_unit: DZD
    units_month_1: Decimal = Field(ge=0)
    growth_pct_month: Decimal = Field(default=Decimal("0.05"), ge=Decimal("-0.5"), le=Decimal("0.5"))
    maturity_month: int = Field(default=12, ge=1, le=120)
    seasonality: tuple[Decimal, ...] = tuple(Decimal("1") for _ in range(12))
    unit_label: str = Field(default="وحدة", min_length=1, max_length=30)
    working_days_month: int = Field(default=30, ge=1, le=31)

    @field_validator("seasonality")
    @classmethod
    def _twelve(cls, v: tuple[Decimal, ...]) -> tuple[Decimal, ...]:
        if len(v) != 12:
            raise ValueError("seasonality يجب أن تحتوي 12 قيمة (شهراً بشهر)")
        if any(x <= 0 for x in v):
            raise ValueError("معاملات الموسمية يجب أن تكون موجبة")
        return v


# ══ التمويل ════════════════════════════════════════════════════════════


class Financing(_Strict):
    """التمويل — يدعم القرض المزدوج لبرامج ANADE/ANGEM.

    لماذا قرضان لا قرض: ANADE = 25% بلا فوائد + 70% بنكي بفائدة مدعّمة.
    تمثيله كقرض تجاري واحد بـ 5% يُبالغ في الكلفة ويُحبط مشروعاً سليماً.
    """

    own_equity: DZD = Decimal("0")
    loan_principal: DZD = Decimal("0")
    annual_rate: Decimal = Field(default=Decimal("0"), ge=0, le=Decimal("1"))
    term_months: int = Field(default=0, ge=0, le=360)
    grace_months: int = Field(default=0, ge=0, le=120)
    day_count: Literal["ACT/360", "ACT/365", "30E/360"] = "ACT/365"

    # القرض الميسّر (ANADE 25% / ANGEM 29%) — بلا فوائد عادةً.
    soft_loan_principal: DZD = Decimal("0")
    soft_loan_annual_rate: Decimal = Field(default=Decimal("0"), ge=0, le=Decimal("1"))
    soft_loan_term_months: int = Field(default=60, ge=0, le=360)
    soft_loan_grace_months: int = Field(default=18, ge=0, le=120)

    # نسبة دعم الفائدة البنكية. 1.0 = مدعّمة كلياً (0% فعلي).
    bank_rate_subsidy_pct: Decimal = Field(default=Decimal("0"), ge=0, le=Decimal("1"))

    @model_validator(mode="after")
    def _consistency(self) -> "Financing":
        if self.term_months and self.grace_months >= self.term_months:
            raise ValueError(
                "الإمهال لا يجوز أن يساوي مدة القرض أو يتجاوزها — لا يوجد سداد للأصل داخل المدة (قرض بالون غير مدعوم)"
            )
        if self.loan_principal > 0 and self.term_months == 0:
            raise ValueError("قرض بمبلغ موجب يحتاج مدة")
        if self.soft_loan_principal > 0 and self.soft_loan_term_months == 0:
            raise ValueError("القرض الميسّر بمبلغ موجب يحتاج مدة")
        if self.soft_loan_principal > 0 and self.soft_loan_grace_months >= self.soft_loan_term_months:
            raise ValueError(
                "إمهال القرض الميسّر لا يجوز أن يساوي مدّته أو يتجاوزها — لا يوجد سداد للأصل داخل المدة (قرض بالون غير مدعوم)"
            )
        return self

    @property
    def effective_bank_rate(self) -> Decimal:
        """المعدّل الفعلي بعد الدعم. 5% مدعومة 100% ⇒ 0."""
        return self.annual_rate * (1 - self.bank_rate_subsidy_pct)

    @property
    def total_funding(self) -> Decimal:
        return self.own_equity + self.loan_principal + self.soft_loan_principal


# ══ الضرائب ════════════════════════════════════════════════════════════


class TaxRegime(_Strict):
    """الضرائب تُقرأ من country_pack، لا تُثبَّت في الكود.

    ══ لماذا حقول كثيرة لا `rate` واحدة ══
    خطأ الإصدار 1: `ifu_rate=0.05` و`ibs_rate=0.19` مفردان.
    الأثر: خدمات محسوبة بـ5% بدل 12% (نصف الضريبة)، والانتقال إلى 19%
    بدل 26% (7 نقاط أقل) — أي أن كل مشروع «يبدو» أربح مما هو.
    """

    # النظام المطبَّق فعلاً.
    regime: Literal["ifu", "ibs", "exempt"] = "ifu"

    # نوع النشاط — يحدّد المعدّلين معاً. مفتاح من `activity_kinds` في الحزمة.
    activity_kind: str = Field(default="goods_trade", min_length=1, max_length=40)
    ifu_eligible: bool = True

    ifu_rate: Decimal = Field(default=Decimal("0.05"), ge=0, le=Decimal("1"))
    ifu_ceiling: DZD = Decimal("8000000")
    ifu_minimum_annual: DZD = Decimal("30000")

    ibs_rate: Decimal = Field(default=Decimal("0.26"), ge=0, le=Decimal("1"))
    ibs_minimum_annual: DZD = Decimal("10000")

    vat_rate: Decimal = Field(default=Decimal("0.19"), ge=0, le=Decimal("1"))
    vat_registered: bool = False

    # هل المبالغ التي أدخلها المستخدم شاملة TVA أم لا؟ سؤال حاسم لا تفصيل:
    # «أبيع القهوة بـ50» يعني 50 يدفعها الزبون = TTC. اعتبارها صافية
    # للنظام الحقيقي يُبالغ في الإيراد 19% في كل شهر من 60 شهراً.
    # والشيء نفسه للتكلفة: «أشتري الكيس بـ30» يعني 30 خرجت من جيبه.
    amounts_are: Literal["TTC", "HT"] = "TTC"

    # اشتراك المشغّل — تكلفة حقيقية على الرواتب.
    cnas_employer_pct: Decimal = Field(default=Decimal("0.26"), ge=0, le=Decimal("1"))

    # CASNOS — على المالك، لا على المشروع، لكنه نقد يخرج فعلاً.
    casnos_annual: DZD = Decimal("43200")
    casnos_in_opex: bool = True

    # إعفاء ضريبي مؤقّت (ANADE 36 شهراً / منطقة ترقية 72 / توظيف +24).
    tax_exemption_months: int = Field(default=0, ge=0, le=120)
    # الحد الأدنى يبقى مستحقاً أثناء الإعفاء (DGI: الإعفاء يرفع المعدّل لا الأرضية).
    exemption_keeps_minimum: bool = True

    @model_validator(mode="after")
    def _eligible_for_ifu(self) -> "TaxRegime":
        if self.regime == "ifu" and not self.ifu_eligible:
            raise ValueError(
                "هذا النشاط مستثنى من IFU قانوناً (Art. 282ter CIDTA). "
                "اختر regime='ibs' — النظام الحقيقي إجباري، لا اختياري."
            )
        return self


# ══ السيناريوهات ═══════════════════════════════════════════════════════


class ScenarioAssumptions(_Strict):
    """شدّات السيناريوهات الثلاثة — **فرضيات معلنة، لا معرفة سوقية**.

    الخطأ السابق: ±40% طلب و±10% سعر و+15% تكلفة كانت مكتوبة داخل
    `scenarios.py` كأنها حقائق. لا مصدر لها، ولا يستطيع المستخدم رؤيتها
    ولا تعديلها، وتُعرض بعد ذلك كأنها «تحليل».

    الآن: هي حقول مدخلات بقيم افتراضية معقولة، تُعرض في الواجهة، وقابلة
    للتعديل. والمحرّك يُصدّر الشدّة المطبَّقة مع كل سيناريو حتى لا تُخفى.
    """

    pessimistic_demand_pct: Decimal = Field(default=Decimal("-0.40"), ge=Decimal("-1"), le=Decimal("0"))
    pessimistic_price_pct: Decimal = Field(default=Decimal("-0.10"), ge=Decimal("-1"), le=Decimal("0"))
    pessimistic_cost_pct: Decimal = Field(default=Decimal("0.15"), ge=Decimal("0"), le=Decimal("1"))

    optimistic_demand_pct: Decimal = Field(default=Decimal("0.30"), ge=Decimal("0"), le=Decimal("2"))
    optimistic_price_pct: Decimal = Field(default=Decimal("0.05"), ge=Decimal("0"), le=Decimal("1"))
    optimistic_cost_pct: Decimal = Field(default=Decimal("0"), ge=Decimal("-1"), le=Decimal("1"))

    def shifts(self) -> tuple[tuple[str, Decimal, Decimal, Decimal], ...]:
        """(الاسم، الطلب، السعر، التكلفة) — مصدر واحد للحقيقة."""
        return (
            ("pessimistic", self.pessimistic_demand_pct, self.pessimistic_price_pct,
             self.pessimistic_cost_pct),
            ("base", Decimal("0"), Decimal("0"), Decimal("0")),
            ("optimistic", self.optimistic_demand_pct, self.optimistic_price_pct,
             self.optimistic_cost_pct),
        )


class SensitivityAssumptions(_Strict):
    """مدى الحساسية — ±20% السابق كان ثابتاً في الكود بلا إعلان."""

    delta_pct: Decimal = Field(default=Decimal("0.20"), ge=Decimal("0.01"), le=Decimal("1"))


# ══ المدخلات الكاملة ════════════════════════════════════════════════════


class FinancialInputs(_Strict):
    schema_version: str = "2.0.0"
    country: str = Field(default="DZ", min_length=2, max_length=2)
    currency: str = Field(default="DZD", min_length=3, max_length=3)
    horizon_months: int = Field(default=60, ge=12, le=120)

    # 5.74% = متوسط الفائدة المرجعية للبنك المركزي، متوسط/طويل الأجل
    # (نشرة 2026-S2، 30-06-2026). 12% السابق كان مُختلقاً — أُزيل.
    # التطبيق يعرض NPV عند ثلاث معدّلات أيضاً، لا عند هذا وحده.
    discount_rate_annual: Decimal = Field(default=Decimal("0.0574"), ge=0, le=Decimal("1"))
    ramp_up_months: int = Field(default=3, ge=0, le=24)

    capex: Capex
    working_capital: WorkingCapital = WorkingCapital()
    opex_fixed: OpexFixed
    opex_variable: OpexVariable
    revenue: Revenue
    financing: Financing
    tax: TaxRegime

    # فرضيات السيناريوهات والحساسية — معلنة وقابلة للتعديل، لا مخفيّة في الكود.
    scenarios: ScenarioAssumptions = ScenarioAssumptions()
    sensitivity: SensitivityAssumptions = SensitivityAssumptions()

    # سحب المالك — ليس مصروفاً ضريبياً، لكنه نقد يخرج.
    # إغفاله يعرض مشروعاً «مربحاً» لا يستطيع صاحبه أن يعيش منه.
    owner_draw_month: DZD = Decimal("0")

    @model_validator(mode="after")
    def _sanity(self) -> "FinancialInputs":
        if self.revenue.price_per_unit <= 0 and self.revenue.units_month_1 > 0:
            raise ValueError("سعر بيع صفر مع وحدات موجبة — إيراد صفر بلا معنى")
        if self.tax.regime == "ibs" and self.tax.amounts_are == "HT" and not self.tax.vat_registered:
            raise ValueError(
                "مبالغ HT بلا تسجيل TVA تمثّل إيراداً غير مُصرَّح به. "
                "اختر amounts_are='TTC' أو vat_registered=True."
            )
        return self

    @property
    def initial_cash_need(self) -> Decimal:
        """«كم أحتاج؟» — السؤال الثاني عند المستخدم.

        يشمل: الاستثمار + المخزون الابتدائي + وسادة نقدية.
        إغفال المخزون يجعل الرقم ناقصاً، ويظهر النقص كنقص سيولة في الشهر الأول.
        """
        capex_total = self.capex.total(self.opex_fixed.rent_month)
        wc = self.working_capital.needs(
            self.opex_fixed.monthly(self.tax.cnas_employer_pct)
        )
        return capex_total + wc

    @property
    def funding_gap_at_start(self) -> Decimal:
        return max(Decimal("0"), self.initial_cash_need - self.financing.total_funding)
