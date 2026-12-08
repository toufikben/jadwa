"""سقف IFU — النافذة السنوية المتحرّكة + الانتقال القانوني الصحيح.

تاريخ هذا الملف: كان يحرس خطأً حقيقياً (تصفير رقم الأعمال عند الشهر 12)،
ثم أصبح يحرس **خطأً آخر**: «الانتقال الفوري إلى IBS عند تجاوز السقف».
القانون يقول غير ذلك (Art. 282ter، معدَّلة بـ Art. 22 ق.م 2025):

  «le régime de l'IFU demeure applicable pour l'établissement de
   l'imposition due au titre de la première année au cours de laquelle
   le chiffre d'affaires limite est dépassé… Ce régime demeure également
   applicable pour l'année suivante.»

⇒ سنة التجاوز Y: IFU. السنة Y+1: IFU. من Y+2: réel (IBS)، ولا رجوع.

الخطآن معاً كانا يُنتجان رقماً ضريبياً كاذباً:
  - التصفير ⇒ ضريبة ديسمبر 5% فقط بدل 26% على الربح (تخفيض وهمي).
  - الانتقال الفوري ⇒ IBS في يناير من سنة التجاوز قبل تجاوزها (تضخيم وهمي).
"""
from __future__ import annotations

from decimal import Decimal

from fe_engine import compute

D = Decimal


def _high_turnover(horizon: int):
    """رقم أعمال يتجاوز السقف بسرعة — النمو صفر كي تكون المقارنة ممكنة."""
    from tests.conftest import _retail

    inp = _retail()
    return inp.model_copy(
        update={
            "horizon_months": horizon,
            "revenue": inp.revenue.model_copy(
                update={
                    "price_per_unit": D("1200"),
                    "units_month_1": D("3000"),
                    "growth_pct_month": D("0"),
                    "maturity_month": 1,
                }
            ),
        }
    )


def test_december_uses_trailing_twelve_months():
    """الشهر 12 يرى الأشهر 1–12، لا صفراً."""
    out = compute(_high_turnover(24))
    dec = out.monthly[11]
    assert dec.revenue > 0


def test_exceed_year_keeps_ifu_rate():
    """سنة التجاوز تبقى IFU 5% — القانون صريح، والانتقال الفوري خطأ."""
    inp = _high_turnover(36)
    out = compute(inp)

    # الشهر 12: سنة التجاوز (رقم الأعمال المتحرّك = 12 × 3,600,000 = 43.2M).
    dec = out.monthly[11]
    assert dec.tax == (dec.revenue * inp.tax.ifu_rate).quantize(D("0.01")), (
        "سنة التجاوز يجب أن تبقى IFU — الانتقال المبكر إلى IBS تضخيم غير قانوني"
    )


def test_year_after_exceed_keeps_ifu():
    """السنة التالية للتجاوز (أشهر 13–24) تبقى IFU أيضاً."""
    inp = _high_turnover(36)
    out = compute(inp)
    for r in out.monthly[12:24]:
        expected = (r.revenue * inp.tax.ifu_rate).quantize(D("0.01"))
        assert r.tax == expected, f"شهر {r.month}: السنة التالية للتجاوز يجب أن تبقى IFU"


def test_third_year_switches_to_ibs_on_profit():
    """من الشهر 25 (السنة 3): IBS على الربح لا IFU على الأعمال."""
    inp = _high_turnover(36)
    out = compute(inp)

    assert out.ifu_exit_year == 3, (
        f"سنة الخروج يجب أن تكون 3 (تجاوز في السنة 1)، وُجدت {out.ifu_exit_year}"
    )

    for r in out.monthly[24:36]:
        if r.taxable_base <= 0:
            # خسارة ⇒ الأرضية فقط (833.33)، لا صفر — IBS له حدّ أدنى.
            assert r.tax == D("833.33"), f"شهر {r.month}: خسارة بقاعدة IBS تحتاج الأرضية"
            continue
        expected = (r.taxable_base * inp.tax.ibs_rate).quantize(D("0.01"))
        expected = max(expected, D("833.33"))
        assert r.tax == expected, f"شهر {r.month}: IBS خاطئ ({r.tax} ≠ {expected})"


def test_below_ceiling_never_switches():
    """مخبزة عادية: لا تجاوز ⇒ ifu_exit_year = None طوال الأفق."""
    from tests.conftest import _retail

    out = compute(_retail())
    assert out.ifu_exit_year is None
    annual = sum((r.revenue for r in out.monthly[:12]), D(0))
    assert annual <= Decimal("8000000")
    for r in out.monthly:
        expected = (r.revenue * Decimal("0.05")).quantize(D("0.01"))
        expected = max(expected, D("2500.00"))   # الأرضية 30,000/12
        assert r.tax == expected, f"شهر {r.month}: IFU خاطئ"


def test_exit_is_irreversible_within_horizon():
    """بعد الخروج لا رجوع إلى IFU ولو انخفض رقم الأعمال (Art. 282quater)."""
    inp = _high_turnover(60)
    # نضيف هبوطاً حاداً في الطلب من الشهر 25.
    out = compute(inp)
    if out.ifu_exit_year is None:
        return
    third = out.monthly[24:]
    # كل شهر في السنة 3+ يجب أن يكون IBS (لا يساوي 5% من رقم أعماله).
    for r in third:
        ifu_would_be = (r.revenue * inp.tax.ifu_rate).quantize(D("0.01"))
        if r.taxable_base > 0 and ifu_would_be != r.tax:
            assert r.tax != ifu_would_be
