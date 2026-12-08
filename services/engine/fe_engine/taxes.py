"""الضرائب الجزائرية — كلها معاملات، لا ثوابت في الكود.

══ ستة أخطاء قانونية كانت هنا، وسبب كل إصلاح ══

1. **IFU 5% لكل الأنشطة.** الواقع: 5% لبيع/إنتاج السلع، **12% للخدمات**
   (Art. 282sexies). مشروع خدمات كان يدفع نصف ضريبته الحقيقية.

2. **الانتقال إلى IBS «رجعي على الشهر».** الواقع (Art. 282ter، ق.م 2025 م.22):
   IFU **يبقى** سنة التجاوز و**السنة التالية**، ثم réel من N+2. الحساب الرجعي
   كان يفرض IBS في كانون الثاني من سنة التجاوز — قبل أن يتجاوز أصلاً.

3. **الانتقال لم يكن يحدث إطلاقاً** في محاولة أولى للإصلاح: الفرعان
   `if exceeded: return X` و`return X` متطابقان ⇒ كود ميت. مشروع كبير كان
   يبقى في IFU 60 شهراً بينما القانون ينقله إلى 26% على الربح من السنة الثالثة.

4. **غياب الحد الأدنى.** 30,000 دج/سنة (Art. 365bis، ق.م 2025 م.29) تُدفع
   ولو كان رقم الأعمال صفراً. إغفالها يجعل المشروع الخاسر يبدو معفى.

5. **الإعفاء الضريبي (ANADE 3 سنوات) غائب تماماً.** الاتجاه معاكس للخطأ 4:
   مشروع مموّل ANADE كان يُفرض عليه 12% من أول شهر، بينما القانون يعفيه
   36 شهراً (و72 في منطقة ترقية). الفرق يقلب القرار.

6. **الحد الأدنى لا يبقى أثناء الإعفاء.** الإعفاء يرفع المعدّل إلى صفر، لكن
   الأرضية تبقى مستحقة — DGI صريحة: «still paying the minimum».

══ تحذير هندسي ══
DUPLICATED_TAX_LOGIC: أي نسخة ثانية من هذه الدالة (كما كان في montecarlo.py)
تنحرف عن هذه بلا خطأ ظاهر. النسخة الوحيدة هي هنا.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_EVEN

from fe_engine.inputs import TaxRegime

Q = Decimal("0.01")


def _q(x: Decimal) -> Decimal:
    q = x.quantize(Q, rounding=ROUND_HALF_EVEN)
    return Decimal("0.00") if q == 0 else q


def year_of(month: int) -> int:
    """سنّة المشروع: الشهر 1-12 = السنة 1، 13-24 = السنة 2 ..."""
    return (month - 1) // 12 + 1


def is_in_exemption(regime: TaxRegime, month: int) -> bool:
    """هل الشهر داخل نافذة الإعفاء؟ الشهر 1 = أول شهر تشغيل."""
    return month <= regime.tax_exemption_months


def monthly_tax(
    regime: TaxRegime,
    *,
    month: int,
    revenue_month: Decimal,
    pretax_profit_month: Decimal,
    annual_revenue_trailing: Decimal,
    ifu_exit_year: int | None,
) -> tuple[Decimal, int | None]:
    """الضريبة الشهرية + سنة الخروج من IFU (تُحدَّث عند أول تجاوز).

    المعاملات صريحة بالاسم لأن الخطأ السابق كان في **ترتيب** الوسائط:
    `monthly_tax(r, revenue, ebitda, annual)` — ثلاث قيم مالية متجاورة
    بلا اسم، فأول تصحيح موضعي يخلط بينها بلا أن يشتكي أي شيء.

    قواعد التجاوز (Art. 282ter، معدَّلة بـ ق.م 2025 م.22، حرفياً):
      «le régime de l'IFU demeure applicable pour l'établissement de
       l'imposition due au titre de la première année au cours de laquelle
       le chiffre d'affaires limite est dépassé… Ce régime demeure également
       applicable pour l'année suivante.»
    ⇒ سنة التجاوز Y: تبقى IFU. السنة Y+1: تبقى IFU. من Y+2: réel (IBS).
    ⇒ وبعدها يبقى réel «quel que soit le montant du chiffre d'affaires»
       (Art. 282quater) — لا رجوع إلى IFU ولو انخفض رقم الأعمال.
    """
    year = year_of(month)

    # ── نافذة الإعفاء (ANADE/ANGEM/CNAC أو علامة ناشئة) ──────────────
    if is_in_exemption(regime, month):
        if not regime.exemption_keeps_minimum:
            return Decimal("0.00"), ifu_exit_year
        floor = (
            regime.ibs_minimum_annual if regime.regime == "ibs" else regime.ifu_minimum_annual
        )
        return _q(floor / Decimal("12")), ifu_exit_year

    if regime.regime == "exempt":
        return Decimal("0.00"), ifu_exit_year

    # ── نظام IFU ────────────────────────────────────────────────────
    if regime.regime == "ifu":
        # تسجيل الخروج: أول سنة يتجاوز فيها رقم الأعمال السنوي السقف.
        if ifu_exit_year is None and annual_revenue_trailing > regime.ifu_ceiling:
            ifu_exit_year = year + 2

        switched = ifu_exit_year is not None and year >= ifu_exit_year
        if not switched:
            computed = revenue_month * regime.ifu_rate
            floor = regime.ifu_minimum_annual / Decimal("12")
            return _q(max(computed, floor)), ifu_exit_year
        # سقط إلى النظام الحقيقي — يُحسب أدناه.

    # ── IBS: على الربح الصافي بعد الاهتلاك ──────────────────────────
    # `pretax_profit_month` **بعد** خصم الاهتلاك (يُمرَّر جاهزاً من calc).
    taxable = max(Decimal("0"), pretax_profit_month)
    computed = taxable * regime.ibs_rate
    floor = regime.ibs_minimum_annual / Decimal("12")
    return _q(max(computed, floor)), ifu_exit_year


def vat_monthly(
    regime: TaxRegime,
    *,
    revenue_ht_month: Decimal,
    cogs_ht_month: Decimal,
) -> Decimal:
    """TVA المستحقة (مخرجات − مدخلات).

    ملاحظتان:
      - مكلّف IFU **معفى**: IFU يدمج TVA نصّاً (Art. 282bis). لذلك لا TVA.
      - الرصيد الدائن لا يُسترد نقداً هنا، يُرحَّل. إظهاره كتدفق موجب كذب.
    """
    if not regime.vat_registered or regime.regime == "ifu":
        return Decimal("0.00")
    out_vat = revenue_ht_month * regime.vat_rate
    in_vat = cogs_ht_month * regime.vat_rate
    return _q(max(Decimal("0"), out_vat - in_vat))


def to_ht(regime: TaxRegime, amount: Decimal) -> Decimal:
    """يحوّل مبلغاً أدخله المستخدم إلى صافي (HT) إن كان الإدخال شاملاً TVA.

    لماذا دالة واحدة للمدخل والمخرج: المستخدم يفكّر نقداً — «أبيع بـ50»
    يعني 50 يدفعها الزبون، «أشتري بـ30» يعني 30 يخرج من جيبه. كلاهما TTC.
    تحويل السعر وحده يُبالغ في الهامش؛ تحويل التكلفة وحدها يُقلّله.
    لماذا مرة واحدة عند المدخل: تحويل مزدوج = إيراد أقل 16% بلا سبب ظاهر.

    IFU معفى من TVA ⇒ لا تحويل. غير مسجّل ⇒ لا تحويل (TVA تكلفة عليه،
    لكنها داخل المبلغ أصلاً، فلا نقتطعها).
    """
    if regime.regime == "ifu" or not regime.vat_registered:
        return amount
    if regime.amounts_are == "HT":
        return amount
    return amount / (1 + regime.vat_rate)


def vat_embedded(regime: TaxRegime, gross_amount: Decimal) -> Decimal:
    """TVA المحتواة في مبلغ TTC أدخله المستخدم — تُحوَّل للخزينة لا لنا."""
    if regime.regime == "ifu" or not regime.vat_registered:
        return Decimal("0")
    if regime.amounts_are == "HT":
        return Decimal("0")
    net = gross_amount / (1 + regime.vat_rate)
    return _q(gross_amount - net)


__all__ = [
    "is_in_exemption",
    "monthly_tax",
    "to_ht",
    "vat_embedded",
    "vat_monthly",
    "year_of",
]
