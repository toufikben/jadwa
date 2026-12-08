"""جدول إطفاء القرض.

قرارات محسومة:
- الفائدة المركبة لا البسيطة (الخطأ الأكثر شيوعاً في النماذج اليدوية).
- خلال فترة الإمهال: الفائدة تُرسمل على الأصل ولا تُدفع.
- day_count صريح: ACT/360 و ACT/365 و 30E/360 تعطي أرقاماً مختلفة فعلاً.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_EVEN

Q = Decimal("0.01")


def _q(x: Decimal) -> Decimal:
    return x.quantize(Q, rounding=ROUND_HALF_EVEN)


def amortization_schedule(
    principal: Decimal,
    annual_rate: Decimal,
    term_months: int,
    grace_months: int = 0,
    day_count: str = "ACT/365",
) -> list[dict]:
    """يُعيد صفوفاً شهرية: month, opening, interest, principal, payment, closing.

    المنطق:
      - أشهر 1..grace: فائدة = opening * r_month؛ الأصل يزداد بها (رسملة).
        الدفعة = 0.
      - بعد الإمهال: قسط ثابت (annuity) على الرصيد المرسمل والمدة المتبقية.

    يرفع ValueError إذا grace_months >= term_months: قرض بلا سداد داخل
    مدته (بالون) غير مُمثَّل هنا، وقبوله كان ينتج جدولة بلا أي دفعة بصمت.
    """
    if principal <= 0 or term_months <= 0:
        return []

    # عقد صريح: الإمهال يجب أن يسبق المدة. `grace == term` غير صالح:
    # يعني قرض «بالون» (المبلغ المرسمل كاملاً يُسدَّد في النهاية) وهو غير
    # مُمثَّل في الجدول — وكان يُعيد صفوفاً بصفر سداد ودون خطأ، فيُحتسب
    # القرض كأنه بلا خدمة دين في NPV. نرفض صراحةً بدل رقم صامت خاطئ.
    if grace_months >= term_months:
        raise ValueError(
            f"فترة الإمهال ({grace_months}) لا يجوز أن تساوي مدة القرض "
            f"({term_months}) أو تتجاوزها — لا يوجد سداد للأصل داخل المدة."
        )

    # معدّل شهري من السنوي حسب day_count.
    # ACT/365: r/12.  ACT/360: r*365/360/12.  30E/360: r/12.
    if day_count == "ACT/360":
        r_month = annual_rate * Decimal(365) / Decimal(360) / Decimal(12)
    elif day_count == "30E/360":
        r_month = annual_rate / Decimal(12)
    else:  # ACT/365
        r_month = annual_rate / Decimal(12)

    rows: list[dict] = []
    opening = principal

    # مرحلة الإمهال: رسملة الفائدة.
    # الفائدة تُقرَّب إلى هللة قبل الرسملة عمداً — هكذا تُمسك الدفاتر
    # الحقيقية (لا تُدين بكسور هللة)، وهو نفسه ما تفعله مرحلة السداد.
    for m in range(1, grace_months + 1):
        interest = _q(opening * r_month)
        closing = opening + interest
        rows.append(
            {
                "month": m,
                "opening": _q(opening),
                "interest": interest,
                "principal": Decimal("0.00"),
                "payment": Decimal("0.00"),
                "closing": _q(closing),
                "capitalized": True,
            }
        )
        opening = closing

    remaining = term_months - len(rows)
    if remaining <= 0:
        return rows

    # قسط ثابت على الرصيد الحالي.
    if r_month == 0:
        payment = _q(opening / Decimal(remaining))
    else:
        factor = (1 + r_month) ** remaining
        payment = _q(opening * r_month * factor / (factor - 1))

    for m in range(len(rows) + 1, term_months + 1):
        interest = _q(opening * r_month)
        princ = payment - interest
        closing = opening - princ
        last = m == term_months
        if last:
            # آخر شهر: تصفية الرصيد بالضبط — يمنع بقايا تقريب.
            princ = opening
            payment_row = _q(opening + interest)
            closing = Decimal("0.00")
        else:
            payment_row = payment
        rows.append(
            {
                "month": m,
                "opening": _q(opening),
                "interest": _q(interest),
                "principal": _q(princ),
                "payment": _q(payment_row),
                "closing": _q(closing),
                "capitalized": False,
            }
        )
        opening = closing

    return rows
