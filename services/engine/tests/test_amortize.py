"""جدول الإطفاء — الفائدة المركبة، الإمهال، day-count."""
from __future__ import annotations

from decimal import Decimal

import pytest

from fe_engine.amortize import amortization_schedule

D = Decimal


def test_schedule_length():
    rows = amortization_schedule(D("600000"), D("0.03"), 48, 6)
    assert len(rows) == 48


def test_balance_closes_to_zero():
    rows = amortization_schedule(D("600000"), D("0.03"), 48, 6)
    assert abs(rows[-1]["closing"]) <= D("0.01")


def test_grace_capitalises_interest():
    """خلال الإمهال: لا دفعة، والأصل يزداد بالفائدة. الرسملة لا تُتجاهل."""
    rows = amortization_schedule(D("600000"), D("0.03"), 48, 6)
    grace = rows[:6]
    assert all(r["payment"] == 0 for r in grace)
    assert all(r["capitalized"] for r in grace)
    assert rows[6]["opening"] > D("600000")


def test_interest_sum_matches_flat_approx():
    principal = D("1000000")
    rate = D("0.12")
    rows = amortization_schedule(principal, rate, 12, 0)
    total_interest = sum(r["interest"] for r in rows)
    # قرض سنة واحدة بفائدة 12%: الفائدة الإجمالية قريبة من 12% من الأصل
    assert D("60000") < total_interest < D("70000")


def test_zero_rate_splits_equally():
    rows = amortization_schedule(D("1200"), D("0"), 12, 0)
    assert all(r["interest"] == 0 for r in rows)
    assert abs(rows[0]["principal"] - D("100")) <= D("0.01")


def test_day_count_changes_result():
    """ACT/360 يعطي فائدة أعلى من ACT/365 لنفس المعدّل السنوي."""
    a = amortization_schedule(D("1000000"), D("0.06"), 36, 0, "ACT/360")
    b = amortization_schedule(D("1000000"), D("0.06"), 36, 0, "ACT/365")
    assert sum(r["interest"] for r in a) > sum(r["interest"] for r in b)


def test_grace_longer_than_term_raises():
    """60 شهر إمهال على قرض 12 شهراً: رفض صريح، لا «قصّ» صامت للمدخلات."""
    with pytest.raises(ValueError, match="الإمهال"):
        amortization_schedule(D("1000"), D("0.1"), 12, 60)


def test_grace_equal_to_term_raises():
    """grace == term: قرض بلا سداد داخل مدته (بالون) — غير مُمثَّل، يُرفض صراحةً."""
    with pytest.raises(ValueError, match="الإمهال"):
        amortization_schedule(D("1000"), D("0.1"), 12, 12)


def test_zero_principal_empty():
    assert amortization_schedule(D("0"), D("0.1"), 24) == []


def test_negative_principal_empty():
    assert amortization_schedule(D("-1000"), D("0.1"), 24) == []


def test_each_opening_equals_previous_closing():
    rows = amortization_schedule(D("750000"), D("0.045"), 36, 9)
    for prev, cur in zip(rows, rows[1:]):
        assert abs(cur["opening"] - prev["closing"]) <= D("0.01")
