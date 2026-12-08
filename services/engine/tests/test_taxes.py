"""الضرائب — القواعد القانونية الحقيقية، لا نسخة مبسّطة منها.

كل اختبار هنا يحرس خطأً وقع فعلاً في الإصدار السابق:

  - IFU 5% لكل الأنشطة (الخدمات 12%).
  - IBS 19% لكل الأنشطة (التجزئة 26%).
  - الانتقال إلى IBS «فور التجاوز» (القانون: سنة التجاوز + التالية، ثم réel).
  - الانتقال لم يحدث أبداً في محاولة إصلاح (فرعان متطابقان ⇒ كود ميت).
  - الحد الأدنى غائب (30,000 IFU / 10,000 IBS تُدفع ولو بصفر رقم أعمال).
  - الإعفاء الضريبي غائب (ANADE 36 شهراً).
  - الحد الأدنى لا يبقى أثناء الإعفاء (DGI: «still paying the minimum»).

الأرقام المرجعية:
  IFU goods 5% · services 12% · auto-entrepreneur 0.5%
  IBS production 19% · BTPH/tourisme 23% · autres 26%
  الحد الأدنى IFU 30,000/سنة · IBS 10,000/سنة · AE 10,000/سنة
"""
from __future__ import annotations

from decimal import Decimal

import pytest

from fe_engine.inputs import TaxRegime
from fe_engine.taxes import is_in_exemption, monthly_tax, to_ht, vat_embedded, year_of

D = Decimal


def _tax(regime, *, month=1, revenue=D("0"), profit=D("0"), trailing=D("0"),
         exit_year=None):
    """نداء مختصر — الوسائط كلمية كي لا يحدث خلط الترتيب."""
    return monthly_tax(
        regime,
        month=month,
        revenue_month=revenue,
        pretax_profit_month=profit,
        annual_revenue_trailing=trailing,
        ifu_exit_year=exit_year,
    )


# ── أساسيات ────────────────────────────────────────────────────────────


def test_exempt_pays_nothing():
    r = TaxRegime(regime="exempt")
    tax, _ = _tax(r, revenue=D("1000000"))
    assert tax == D("0.00")


def test_ifu_on_revenue_not_profit():
    """IFU يُدفع حتى مع خسارة — هذا الفرق الجوهري عن IBS."""
    r = TaxRegime(regime="ifu", ifu_rate=D("0.05"))
    tax, _ = _tax(r, revenue=D("1000000"), profit=D("-300000"))
    assert tax == D("50000.00")


def test_ibs_on_profit_only():
    r = TaxRegime(regime="ibs", ibs_rate=D("0.19"))
    tax, _ = _tax(r, profit=D("200000"))
    assert tax == D("38000.00")


def test_ibs_still_pays_minimum_on_loss():
    """الحد الأدنى 10,000/سنة (Art. 356-9) — يُدفع ولو كانت النتيجة عجزاً.

    الخطأ السابق: خسارة ⇒ صفر. يظهر المشروع الخاسر «معفى» وهو ليس كذلك،
    فيُبالغ في تدفقه النقدي 833 دج/شهر.
    """
    r = TaxRegime(regime="ibs", ibs_rate=D("0.19"), ibs_minimum_annual=D("10000"))
    tax, _ = _tax(r, profit=D("-200000"))
    assert tax == D("833.33")


def test_ifu_floor_on_zero_revenue():
    """مكلّف IFU برقم أعمال صفر يدفع 30,000/سنة = 2,500/شهر.

    الخطأ السابق: صفر ضريبة ⇒ المشروع الخاسر يبدو معفى تماماً.
    """
    r = TaxRegime(regime="ifu", ifu_rate=D("0.12"), ifu_minimum_annual=D("30000"))
    tax, _ = _tax(r, revenue=D("0"))
    assert tax == D("2500.00")


def test_ifu_rate_differs_by_activity():
    """خدمات 12%، سلع 5% — نفس رقم الأعمال، ضريبة مختلفة."""
    goods = TaxRegime(regime="ifu", ifu_rate=D("0.05"))
    services = TaxRegime(regime="ifu", ifu_rate=D("0.12"))
    g, _ = _tax(goods, revenue=D("2000000"))
    s, _ = _tax(services, revenue=D("2000000"))
    assert g == D("100000.00")
    assert s == D("240000.00")


# ── الانتقال IFU → IBS: القانون الحقيقي ───────────────────────────────
# Art. 282ter CIDTA كما عدّله Art. 22 من ق.م 2025 (JO 84 / 26-12-2024):
# «le régime demeure applicable pour l'année au cours de laquelle le
#  chiffre d'affaires limite est dépassé… demeure également applicable pour
#  l'année suivante» ⇒ سنة التجاوز + السنة التالية، ثم réel من N+2.


def test_year_of_boundaries():
    assert year_of(1) == 1
    assert year_of(12) == 1
    assert year_of(13) == 2
    assert year_of(24) == 2
    assert year_of(25) == 3


def test_ceiling_exceeded_records_exit_two_years_later():
    """تجاوز في السنة 1 ⇒ الخروج في السنة 3 (سنة التجاوز + التالية تبقى IFU)."""
    r = TaxRegime(regime="ifu", ifu_rate=D("0.05"), ifu_ceiling=D("8000000"))
    _, exit_year = _tax(r, month=6, revenue=D("1000000"), trailing=D("9000000"))
    assert exit_year == 3


def test_stays_ifu_in_exceed_year_and_next_year():
    """شهر 12 (سنة 1) وشهر 18 (سنة 2) يبقى كلاهما IFU — لا انتقال رجعي."""
    r = TaxRegime(regime="ifu", ifu_rate=D("0.05"), ifu_ceiling=D("8000000"))
    for month in (12, 18, 24):
        tax, exit_year = _tax(
            r, month=month, revenue=D("1000000"), trailing=D("9000000"), exit_year=3
        )
        assert exit_year == 3
        assert tax == D("50000.00"), f"شهر {month}: انتقل مبكراً إلى IBS"


def test_switches_to_ibs_from_exit_year():
    """من السنة 3 (شهر 25): IBS على الربح لا IFU على الأعمال."""
    r = TaxRegime(
        regime="ifu", ifu_rate=D("0.05"), ibs_rate=D("0.26"),
        ifu_ceiling=D("8000000"), ibs_minimum_annual=D("10000"),
    )
    tax, _ = _tax(
        r, month=25, revenue=D("1000000"), profit=D("200000"),
        trailing=D("9000000"), exit_year=3,
    )
    # 200,000 × 26% = 52,000 — لا 5% من المليون (50,000).
    assert tax == D("52000.00")


def test_never_returns_to_ifu_after_exit():
    """لو انخفض رقم الأعمال تحت السقف بعد الخروج، يبقى réel (Art. 282quater)."""
    r = TaxRegime(
        regime="ifu", ifu_rate=D("0.05"), ibs_rate=D("0.26"),
        ifu_ceiling=D("8000000"), ibs_minimum_annual=D("10000"),
    )
    tax, exit_year = _tax(
        r, month=30, revenue=D("50000"), profit=D("100000"),
        trailing=D("500000"), exit_year=3,
    )
    assert exit_year == 3
    assert tax == D("26000.00")  # 100,000 × 26%


def test_below_ceiling_stays_ifu_forever():
    r = TaxRegime(regime="ifu", ifu_rate=D("0.05"), ifu_ceiling=D("8000000"))
    for month in (1, 12, 24, 60):
        tax, exit_year = _tax(
            r, month=month, revenue=D("500000"), trailing=D("6000000")
        )
        assert exit_year is None
        assert tax == D("25000.00")


# ── الإعفاء الضريبي (ANADE / ANGEM / CNAC) ────────────────────────────


def test_exemption_window_boundaries():
    r = TaxRegime(tax_exemption_months=36)
    assert is_in_exemption(r, 1)
    assert is_in_exemption(r, 36)
    assert not is_in_exemption(r, 37)


def test_exemption_raises_rate_to_zero_but_keeps_floor():
    """الإعفاء لا يُلغي الأرضية — DGI: «still paying the minimum».

    الخطأ السابق: إعفاء ⇒ صفر ضريبة تماماً، فيبدو المشروع المموّل ANADE
    أنفع مما هو بـ 2,500 دج/شهر.
    """
    r = TaxRegime(regime="ifu", ifu_rate=D("0.12"), tax_exemption_months=36,
                  ifu_minimum_annual=D("30000"))
    tax, _ = _tax(r, month=6, revenue=D("2000000"))
    assert tax == D("2500.00")   # الأرضية لا 240,000 (12% من مليونين)


def test_exemption_uses_ibs_floor_when_regime_is_ibs():
    r = TaxRegime(regime="ibs", ibs_rate=D("0.26"), tax_exemption_months=36,
                  ibs_minimum_annual=D("10000"))
    tax, _ = _tax(r, month=6, profit=D("200000"))
    assert tax == D("833.33")


def test_after_exemption_rate_returns():
    r = TaxRegime(regime="ifu", ifu_rate=D("0.12"), tax_exemption_months=36,
                  ifu_minimum_annual=D("30000"))
    tax, _ = _tax(r, month=37, revenue=D("1000000"))
    assert tax == D("120000.00")


# ── TVA ────────────────────────────────────────────────────────────────


def test_vat_not_registered_is_zero():
    r = TaxRegime(vat_registered=False)
    assert vat_embedded(r, D("1190000")) == D("0.00")


def test_ifu_pays_no_vat():
    """مكلّف IFU معفى من TVA نصّاً (Art. 282bis) — حتى لو vat_registered=True."""
    r = TaxRegime(regime="ifu", vat_registered=True, vat_rate=D("0.19"))
    assert vat_embedded(r, D("1190000")) == D("0.00")
    assert to_ht(r, D("1190000")) == D("1190000")


def test_vat_embedded_from_ttc():
    """TTC 1,190,000 عند 19% ⇒ 190,000 TVA تُحوَّل للخزينة."""
    r = TaxRegime(regime="ibs", vat_registered=True, vat_rate=D("0.19"))
    assert vat_embedded(r, D("1190000")) == D("190000.00")
    assert to_ht(r, D("1190000")) == D("1000000.00")


def test_ht_input_not_converted_again():
    """مدخل HT لا يُحوَّل مرتين — تحويل مزدوج = إيراد أقل 16% بلا سبب."""
    r = TaxRegime(regime="ibs", vat_registered=True, vat_rate=D("0.19"),
                  amounts_are="HT")
    assert to_ht(r, D("1000000")) == D("1000000")
    assert vat_embedded(r, D("1000000")) == D("0.00")


def test_regime_ibs_rejects_ifu_ineligible_activity():
    """نشاط مستثنى من IFU لا يمكن إعلانه IFU — القانون إجباري لا اختياري."""
    with pytest.raises(ValueError, match="مستثنى من IFU"):
        TaxRegime(regime="ifu", ifu_eligible=False)
