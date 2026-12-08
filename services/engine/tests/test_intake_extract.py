"""استخلاص أرقام المستخدم — من المحرّك الحتمي، لا نموذج.

الاختبار الأهمّ هنا ليس «هل استخرجنا الرقم؟» بل **«هل نرفض رقماً لم يُكتب؟»**.
المساعد الذي يُخطئ في الاستخلاص مزعج. المساعد الذي يُنشئ رقماً يُدخَل في
محرّك مالي ثم في تقرير جدوى — كارثة. لذلك نصف الاختبارات على الحارس.
"""
from __future__ import annotations

from decimal import Decimal

import pytest

from intake.extract import (
    Candidate,
    UnverifiedNumber,
    extract,
    extract_verified,
    iter_candidates,
    normalize,
    verify,
)

# ── الأرقام والمضاعفات ─────────────────────────────────────────────────


def values(text: str) -> list[Decimal]:
    return [c.value for c in iter_candidates(text)]


def test_plain_integer():
    assert values("الإيجار 45000") == [Decimal(45000)]


def test_thousands_with_arabic_separator():
    """`1٬419٬000` شائعة في الجزائر — كانت تُقرأ 1 أو تفشل."""
    assert values("رأس المال 1٬419٬000 دج") == [Decimal(1419000)]


def test_thousands_with_ascii_comma():
    assert values("فرن بـ 900,000 دج") == [Decimal(900000)]


def test_alf_multiplier():
    assert values("الإيجار 45 ألف") == [Decimal(45000)]


def test_alf_spaced_multiplier():
    assert values("الإيجار 45  ألف") == [Decimal(45000)]


def test_million_multiplier():
    assert values("المشروع يكلف 2 مليون") == [Decimal(2000000)]


def test_milliards():
    assert values("استثمار 1.5 مليار") == [Decimal("1500000000")]


def test_half_million_without_digits():
    """«نصف مليون» بلا رقم — كسر + مضاعف. كانت تُهمَل تماماً."""
    got = values("نصف مليون دج للعتاد")
    assert got == [Decimal("500000")]


def test_quarter_million():
    assert values("ربع مليون") == [Decimal("250000")]


def test_decimal_price():
    assert values("نبيع الخبزة بـ 10.5 دج") == [Decimal("10.5")]


def test_hindi_arabic_digits():
    """٤٥ ألف — أرقام عربية-هندية، شائعة في لوحات المفاتيح العربية."""
    assert values("الإيجار ٤٥ ألف") == [Decimal(45000)]


def test_two_numbers_in_sentence():
    assert values("الإيجار 45 ألف والسعر 10 دج") == [Decimal(45000), Decimal(10)]


def test_quote_matches_source_exactly():
    """الاقتباس يجب أن يكون مقتطعاً حرفياً — لا إعادة صياغة."""
    text = "الإيجار 45 ألف دج شهرياً"
    for c in iter_candidates(text):
        assert c.quote in text
        assert text[c.start:c.end] == c.quote


def test_positions_survive_arabic_separators():
    """الحذف كان يُزيح كل موضع بعد الفاصلة العربية — عيب حقيقي أُصلح."""
    text = "رأس المال 1٬419٬000 دج والإيجار 45 ألف"
    for c in iter_candidates(text):
        assert text[c.start:c.end] == c.quote


# ── التصنيف ────────────────────────────────────────────────────────────


def fields(text: str) -> dict[str, Decimal]:
    return {c.field: c.value for c in extract(text) if c.field}


def test_classify_rent():
    assert fields("الإيجار الشهري 45 ألف")["rent_month"] == Decimal(45000)


def test_classify_capex():
    assert fields("الفرن يكلف 900 ألف")["capex"] == Decimal(900000)


def test_classify_price():
    assert fields("سعر البيع 10 دج")["price_per_unit"] == Decimal(10)


def test_unit_cost_wins_over_capex():
    """«تكلفة الوحدة» تُطابق أيضاً كلمة «تكلفة». الأخصّ يجب أن يفوز."""
    assert fields("تكلفة الوحدة 3 دج")["unit_cost"] == Decimal(3)


def test_classify_salaries():
    assert fields("الرواتب 120 ألف شهرياً")["salaries_month"] == Decimal(120000)


def test_full_sentence_classification():
    text = "سعر البيع 10 دج، تكلفة الوحدة 3 دج، الإيجار 45 ألف، والفرن 900 ألف."
    f = fields(text)
    assert f["price_per_unit"] == Decimal(10)
    assert f["unit_cost"] == Decimal(3)
    assert f["rent_month"] == Decimal(45000)
    assert f["capex"] == Decimal(900000)


def test_unclassified_number_is_kept_not_dropped():
    """رقم بلا كلمة دالّة يُعاد بـ field=None. الإسقاط الصامت يُخفي معلوماً."""
    got = extract("عندي 7 أشياء")
    assert len(got) >= 1
    assert any(c.field is None for c in got)


def test_following_unit_word_beats_previous_sentence_verb():
    """«…نبيع الخبزة بـ 10 دج… نبيع 10 آلاف خبزة» — كانت تُصنّف السعر وحدةً.

    «نبيع» من الجملة السابقة أقرب إلى «10 آلاف» من «خبزة» الملتصقة به.
    الالتصاق النحوي يجب أن يغلب المسافة الخام.
    """
    text = (
        "نفتح مخبزة. الإيجار 45 ألف، ونبيع الخبزة بـ 10 دج وتكلفتنا 3 دج. "
        "نبيع 10 آلاف خبزة في الشهر."
    )
    f = {c.field: c.value for c in extract_verified(text) if c.field}
    assert f["price_per_unit"] == Decimal(10)
    assert f["unit_cost"] == Decimal(3)
    assert f["units_month"] == Decimal(10000)


def test_full_pipeline_letter_case():
    """حالة كاملة: نصّ حرّ ← كل الحقول الستّة المطلوبة."""
    text = (
        "نفتح مخبزة في البليدة. الإيجار 45 ألف شهرياً، الرواتب 120 ألف، "
        "الفرن والعتاد 900 ألف، ونبيع الخبزة بـ 10 دج وتكلفتنا 3 دج. "
        "نبيع 10 آلاف خبزة في الشهر."
    )
    f = {c.field: c.value for c in extract_verified(text) if c.field}
    assert f == {
        "rent_month": Decimal(45000),
        "salaries_month": Decimal(120000),
        "capex": Decimal(900000),
        "price_per_unit": Decimal(10),
        "unit_cost": Decimal(3),
        "units_month": Decimal(10000),
    }


def test_cafe_case_window_does_not_cross_sentence_boundary():
    """«…التجهيز 2 مليون، سعر القهوة 80 دج…» — حالة مقهى كاملة.

    عيبان حقيقيان كانا هنا:
      1. «التجهيز» من الجملة السابقة دخل نافذة «80» فصار سعر القهوة رأسَ مال.
      2. «300 قهوة» لم تُطابق أي وحدة عدّ لأن «قهوة» لم تكن في القائمة.
    كلا العيبين يُنتجان جدوى كاذبة: capex مضاعف وسعر بيع ضائع.
    """
    text = (
        "مقهى في وهران. كراء المحل 80 ألف في الشهر، العمال 150 ألف، "
        "التجهيز 2 مليون، سعر القهوة 80 دج وتكلفتنا 25 دج، "
        "ونبيع 300 قهوة في اليوم."
    )
    f = {c.field: c.value for c in extract_verified(text) if c.field}
    assert f["rent_month"] == Decimal(80000)
    assert f["salaries_month"] == Decimal(150000)
    assert f["capex"] == Decimal(2000000)
    assert f["price_per_unit"] == Decimal(80)
    assert f["unit_cost"] == Decimal(25)
    assert f["units_month"] == Decimal(300)


# ── الحارس — الجزء الأهمّ ──────────────────────────────────────────────



def test_verify_accepts_honest_extraction():
    text = "الإيجار 45 ألف دج"
    verify(extract(text), text)


def test_verify_rejects_invented_quote():
    """اقتباس غير موجود حرفياً في النصّ = رفض."""
    text = "الإيجار 45 ألف"
    fake = Candidate(value=Decimal(45000), quote="الإيجار 450 ألف", start=0, end=15)
    with pytest.raises(UnverifiedNumber, match="غير موجود"):
        verify([fake], text)


def test_verify_rejects_value_not_derived_from_quote():
    """أخطر حالة: اقتباس صحيح وموضع صحيح، لكن القيمة مضاعفة 10×."""
    text = "الإيجار 45 ألف"
    honest = extract(text)[0]
    tampered = Candidate(
        value=honest.value * 10,
        quote=honest.quote,
        start=honest.start,
        end=honest.end,
    )
    with pytest.raises(UnverifiedNumber, match="لا تُشتق"):
        verify([tampered], text)


def test_verify_rejects_wrong_position():
    """اقتباس صحيح منسوب لموضع خاطئ — يُبرز للمستخدم سطراً لا علاقة له."""
    text = "الإيجار 45 ألف والفرن 900 ألف"
    c = extract(text)[0]
    moved = Candidate(value=c.value, quote=c.quote, start=20, end=27)
    with pytest.raises(UnverifiedNumber):
        verify([moved], text)


def test_verify_rejects_empty_quote():
    text = "الإيجار 45 ألف"
    with pytest.raises(UnverifiedNumber, match="بلا اقتباس"):
        verify([Candidate(value=Decimal(1), quote="   ", start=0, end=3)], text)


def test_extract_verified_on_realistic_text():
    text = (
        "نفتح مخبزة في البليدة. الإيجار 45 ألف شهرياً، الرواتب 120 ألف، "
        "الفرن والعتاد 900 ألف، ونبيع الخبزة بـ 10 دج وتكلفتنا 3 دج."
    )
    got = extract_verified(text)
    assert len(got) >= 4
    f = {c.field: c.value for c in got if c.field}
    assert f["rent_month"] == Decimal(45000)
    assert f["salaries_month"] == Decimal(120000)
    assert f["capex"] == Decimal(900000)
    assert f["price_per_unit"] == Decimal(10)


def test_no_hallucination_on_empty_text():
    assert extract_verified("") == []
    assert extract_verified("نريد فتح مشروع") == []


# ── حدود معقولة ────────────────────────────────────────────────────────


def test_implausible_value_flagged():
    """رقم أكبر من أي مشروع فردي = خطأ إدخال، لا مشروع."""
    c = Candidate(value=Decimal(10) ** 15, quote="x", start=0, end=1)
    assert not c.is_plausible


def test_zero_is_rejected():
    c = Candidate(value=Decimal(0), quote="0", start=0, end=1)
    assert not c.is_plausible


def test_normalize_preserves_length():
    """أساس الحارس كله: التطبيع لا يُزيح المواضع."""
    samples = ["الإيجار ٤٥ ألف", "1٬419٬000 دج", "سعر 10.5", "abc"]
    for s in samples:
        assert len(normalize(s)) == len(s)
