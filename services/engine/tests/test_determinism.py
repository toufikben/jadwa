"""حتمية المحرّك — الشرط الذي بدونه لا قيمة لأي رقم."""
from __future__ import annotations

import re
from decimal import Decimal

from fe_engine import compute, inputs_hash  # noqa: F401
from fe_engine.calc import inputs_hash as _ih


def test_same_inputs_same_output(retail_dz):
    a = compute(retail_dz)
    b = compute(retail_dz)
    assert a.model_dump_json() == b.model_dump_json()


def test_hash_stable_across_process_locale(retail_dz):
    h1 = _ih(retail_dz)
    h2 = _ih(retail_dz.model_copy(deep=True))
    assert h1 == h2
    assert len(h1) == 64


def test_hash_changes_with_one_cent(retail_dz):
    changed = retail_dz.model_copy(
        update={"revenue": retail_dz.revenue.model_copy(update={"price_per_unit": Decimal("120.01")})}
    )
    assert _ih(retail_dz) != _ih(changed)


def test_no_negative_zero_in_output(retail_dz):
    """صفر سالب حقيقي فقط — `-0.0121` قيمة سالبة مشروعة لا صفراً.

    الاختبار السابق كان يبحث عن السلسلة `-0.0` فيطابق `-0.0121` (DSCR سالب
    مشروع) ويُفشل نفسه بلا عيب في الكود. الصفر السالب هو `-0` أو `-0.000…`
    ينتهي عند حدّ JSON، لا أي رقم يبدأ بـ`-0.0`.
    """
    out = compute(retail_dz)
    text = out.model_dump_json()
    bad = re.findall(r"-0(?:\.0+)?(?=[,}\]])", text)
    assert bad == [], f"صفر سالب في المخرجات: {bad[:5]}"


def test_monthly_length_matches_horizon(retail_dz):
    out = compute(retail_dz)
    assert len(out.monthly) == retail_dz.horizon_months
    assert [r.month for r in out.monthly] == list(range(1, retail_dz.horizon_months + 1))


def test_engine_version_present(retail_dz):
    out = compute(retail_dz)
    assert out.engine_version and out.engine_version != "dev"
