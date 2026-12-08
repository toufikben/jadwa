"""جسر الحزمة → المحرّك.

السؤال الحاكم: هل يمكن لرقم ضريبي غير مُتحقَّق أن يصل إلى الحساب؟
الجواب يجب أن يكون «لا» في كل مسار، لا في المسار الشائع فقط.

تغيير عقد (v2): الجسر لم يعد يقبل `declared` (النظام الذي يختاره المستخدم).
السبب: النظام **ليس اختياراً**، بل نتيجة قانونية لنوع النشاط. تمريره كان
يسمح لمستخدم بأن يعلن IFU لنشاط محظور (BTPH، جملة، استيراد للبيع، مقهى
غير مصنّف…) فيدفع 5% بدل 23/26% — رقم كاذب يبدو مشروعاً.
"""
from __future__ import annotations

import sys
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]  # feasibility-engine/
for p in (ROOT / "services/engine", ROOT / "packages"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from country_pack import PackError, load_pack, tax_regime_from_pack  # noqa: E402
from fe_engine.inputs import FinancialInputs, TaxRegime  # noqa: E402


@pytest.fixture(scope="module")
def pack():
    return load_pack("dz")


# ── البناء الصحيح ──────────────────────────────────────────────────────


def test_builds_regime_for_goods_trade(pack):
    fields = tax_regime_from_pack(pack, activity_kind="goods_trade")
    regime = TaxRegime(**fields)
    assert regime.regime == "ifu"
    assert regime.ifu_rate == Decimal("0.05")
    assert regime.ifu_ceiling == Decimal("8000000")
    assert regime.ibs_rate == Decimal("0.26")   # تجزئة ⇒ 26% لا 19%
    assert regime.vat_rate == Decimal("0.19")


def test_services_use_twelve_percent(pack):
    """خدمات: IFU 12% لا 5%. الفرق يُضاعف الضريبة على نفس رقم الأعمال."""
    fields = tax_regime_from_pack(pack, activity_kind="services")
    assert fields["ifu_rate"] == Decimal("0.12")
    assert fields["regime"] == "ifu"


def test_goods_production_uses_nineteen_percent_ibs(pack):
    """إنتاج السلع: 19% عند النظام الحقيقي — لا 26%."""
    fields = tax_regime_from_pack(pack, activity_kind="goods_production")
    assert fields["ibs_rate"] == Decimal("0.19")
    assert fields["regime"] == "ifu"


@pytest.mark.parametrize(
    "kind,expected_ibs",
    [("btph", "0.23"), ("tourism", "0.23"), ("wholesale_import", "0.26"),
     ("other_excluded", "0.26")],
)
def test_ifu_ineligible_activities_forced_to_ibs(pack, kind, expected_ibs):
    """نشاط مستثنى من IFU ⇒ النظام الحقيقي إجبارياً، بمعدّله الصحيح."""
    fields = tax_regime_from_pack(pack, activity_kind=kind)
    assert fields["regime"] == "ibs"
    assert fields["ifu_eligible"] is False
    assert fields["ibs_rate"] == Decimal(expected_ibs)
    assert fields["ifu_rate"] == Decimal("0")


def test_auto_entrepreneur_has_own_ceiling_and_floor(pack):
    """مقاول ذاتي: 0.5%، سقف 5 ملايين، أرضية 10,000 — لا 8M/30,000."""
    fields = tax_regime_from_pack(pack, activity_kind="auto_entrepreneur")
    assert fields["ifu_rate"] == Decimal("0.005")
    assert fields["ifu_ceiling"] == Decimal("5000000")
    assert fields["ifu_minimum_annual"] == Decimal("10000")


def test_regime_is_a_valid_model_for_every_kind(pack):
    """كل نوع نشاط يجب أن يُنتج `TaxRegime` صالحاً بلا تعديل."""
    from country_pack import activity_kinds

    for kind in activity_kinds(pack):
        TaxRegime(**tax_regime_from_pack(pack, activity_kind=kind))


def test_unknown_activity_rejected(pack):
    with pytest.raises(PackError, match="نوع نشاط غير معروف"):
        tax_regime_from_pack(pack, activity_kind="restaurant_luxury")


def test_activity_table_missing_rejected(pack):
    broken = replace(pack, raw={**pack.raw, "activity_kinds": {}})
    with pytest.raises(PackError, match="activity_kinds"):
        tax_regime_from_pack(broken, activity_kind="goods_trade")


# ── الرفض: القاعدة الجوهرية ────────────────────────────────────────────


def test_pending_rate_is_rejected(pack):
    """معدّل pending لا يصل إلى الحساب — ولو كان الرقم صحيحاً واقعياً."""
    broken = replace(
        pack, taxes={**pack.taxes, "ibs": replace(pack.taxes["ibs"], status="pending")}
    )
    with pytest.raises(PackError, match="لم يُتحقَّق"):
        tax_regime_from_pack(broken, activity_kind="goods_trade")


@pytest.mark.parametrize("key", ["ifu", "ibs", "vat"])
def test_each_core_rate_is_guarded(pack, key):
    """كل معدّل أساسي محمي على حدة — لا واحد فقط."""
    broken = replace(
        pack, taxes={**pack.taxes, key: replace(pack.taxes[key], status="pending")}
    )
    with pytest.raises(PackError):
        tax_regime_from_pack(broken, activity_kind="goods_trade")


def test_pending_ceiling_is_rejected(pack):
    """سقف pending لا يُستخدم: لا نعرف متى ينتقل IFU إلى IBS."""
    rule = replace(pack.taxes["ifu"], ceiling_status="pending")
    broken = replace(pack, taxes={**pack.taxes, "ifu": rule})
    with pytest.raises(PackError, match="غير مُتحقَّق"):
        tax_regime_from_pack(broken, activity_kind="goods_trade")


def test_missing_ceiling_is_rejected(pack):
    """سقف غائب = لا سقف معروف. رفض لا صفر."""
    rule = replace(pack.taxes["ifu"], ceiling=None)
    broken = replace(pack, taxes={**pack.taxes, "ifu": rule})
    with pytest.raises(PackError, match="سقف IFU مفقود"):
        tax_regime_from_pack(broken, activity_kind="goods_trade")


def test_missing_rate_is_rejected(pack):
    broken = replace(pack, taxes={k: v for k, v in pack.taxes.items() if k != "ibs"})
    with pytest.raises(PackError, match="ibs مفقود"):
        tax_regime_from_pack(broken, activity_kind="goods_trade")


def test_require_verified_false_allows_pending(pack):
    """المسار المتساهل للتشخيص فقط — ويجب أن يكون صريحاً."""
    broken = replace(
        pack, taxes={**pack.taxes, "ibs": replace(pack.taxes["ibs"], status="pending")}
    )
    fields = tax_regime_from_pack(
        broken, activity_kind="goods_trade", require_verified=False
    )
    assert fields["ibs_rate"] == Decimal("0.26")


def test_missing_cnas_rate_is_rejected(pack):
    """26% ليست «افتراضية معقولة» — هي رقم قانوني. غيابها عطل في الحزمة."""
    broken = replace(
        pack, contributions={k: v for k, v in pack.contributions.items() if k != "cnas"}
    )
    with pytest.raises(PackError, match="cnas"):
        tax_regime_from_pack(broken, activity_kind="goods_trade")


# ── لا انحراف بين الحزمة والمحرّك ──────────────────────────────────────


def test_ibs_rate_comes_from_activity_table_not_tax_rule(pack):
    """المعدّل من جدول النشاط، لا من قاعدة IBS العامة (التي تحمل 26% كأعلى).

    لو قرأ الجسر `pack.taxes['ibs'].rate` لتلقّى 26% دائماً، ولخسر إنتاج
    السلع 7 نقاط ضريبية قانونية.
    """
    fields = tax_regime_from_pack(pack, activity_kind="goods_production")
    assert fields["ibs_rate"] == Decimal("0.19")
    # القاعدة العامة تحمل 26% (أعلى المعدّلات) للعرض — لكن الجسر لا يستخدمها.
    assert pack.taxes["ibs"].rate == Decimal("0.26")


def test_regime_works_inside_full_inputs(pack):
    """الجسر + المحرّك معاً: مدخلات كاملة صالحة."""
    helper = sys.modules.get("conftest") or sys.modules.get("tests.conftest")
    if helper is None:
        pytest.skip("conftest غير متاح كـ module في هذا المشغّل")

    base = helper._retail()  # type: ignore[attr-defined]
    fields = tax_regime_from_pack(pack, activity_kind="goods_trade")
    merged = FinancialInputs(**{**base.model_dump(), "tax": fields})
    assert merged.tax.ifu_rate == Decimal("0.05")
    assert merged.tax.ifu_ceiling == Decimal("8000000")
    assert merged.tax.cnas_employer_pct == Decimal("0.26")
    assert merged.tax.casnos_annual == Decimal("43200")
