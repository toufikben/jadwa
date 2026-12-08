"""اختبارات الحزمة القطرية — العقد الذي يجعل النواة عالمية.

أهم ما يُختبر هنا ليس «هل تُحمَّل الحزمة» بل **هل ترفض الخطر**:
رقم ضريبي غير مُتحقَّق يجب أن يُوقف الإنتاج، لا أن يمرّ بصمت.
"""
from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]  # feasibility-engine/
sys.path.insert(0, str(ROOT / "packages"))

from country_pack import PackError, available_packs, load_pack, parse_yaml  # noqa: E402


@pytest.fixture(scope="module")
def dz():
    return load_pack("dz")


# ── التحميل والبيانات الأساسية ──────────────────────────────────────────


def test_dz_pack_is_available():
    assert "DZ" in available_packs()


def test_dz_core_identity(dz):
    assert dz.code == "DZ"
    assert dz.currency == "DZD"
    assert dz.locale == "ar-DZ"
    assert dz.timezone == "Africa/Algiers"
    assert dz.day_count == "ACT/365"


def test_dz_tax_rates_are_consistent_with_pack_body(dz):
    """الحزمة متسقة داخلياً — وإلا فأيّ رقم منها يُصدَّق؟

    `taxes.ifu.rate` صار `None` عمداً: معدّلات IFU في جدول `activity_kinds`
    (5% سلع، 12% خدمات، 0.5% مقاول ذاتي). تمثيلها بمعدّل واحد كان الخطأ
    الأصلي (5% للجميع). لذلك نتحقّق من الجدول لا من حقل واحد.
    """
    from country_pack import activity_kinds

    assert dz.taxes["ifu"].rate is None, "IFU لا يحمل معدّلاً واحداً — معدّلاته بالنشاط"
    kinds = activity_kinds(dz)
    assert kinds["goods_trade"]["ifu_rate"] == "0.05"
    assert kinds["services"]["ifu_rate"] == "0.12"
    assert kinds["auto_entrepreneur"]["ifu_rate"] == "0.005"

    # IBS يحمل أعلى المعدّلات للعرض فقط (19/23/26) — والجسر يقرأ الجدول.
    assert dz.taxes["ibs"].rate == Decimal("0.26")
    assert dz.taxes["vat"].rate == Decimal("0.19")
    assert dz.taxes["ifu"].ceiling == Decimal("8000000")


def test_dz_legal_numbers_are_the_2026_ones(dz):
    """الأرقام القانونية الحرجة — كل واحد منها كان خطأً في إصدار سابق."""
    # الحد الأدنى IFU ارتفع من 10,000 إلى 30,000 (ق.م 2025 م.29، Art. 365bis).
    assert dz.taxes["ifu"].ceiling == Decimal("8000000")
    ifu_body = dz.raw["taxes"]["ifu"]
    assert Decimal(ifu_body["minimum_annual"]) == Decimal("30000")

    # IBS أرضية 10,000 (Art. 356-9).
    ibs_body = dz.raw["taxes"]["ibs"]
    assert Decimal(ibs_body["minimum_annual"]) == Decimal("10000")
    assert Decimal(ibs_body["rate_production"]) == Decimal("0.19")
    assert Decimal(ibs_body["rate_btph_tourism"]) == Decimal("0.23")
    assert Decimal(ibs_body["rate_other"]) == Decimal("0.26")

    # TVA: 19% و 9% (Art. 21 و23 CTCA).
    vat_body = dz.raw["taxes"]["vat"]
    assert Decimal(vat_body["rate_standard"]) == Decimal("0.19")
    assert Decimal(vat_body["rate_reduced"]) == Decimal("0.09")


def test_casnos_figures_match_decree_26_257(dz):
    """CASNOS: 15%، أرضية 43,200، سقف 864,000، سنة أولى 288,000.

    32,400 كان الرقم القديم — استُبدل بمرسوم 26-257 (JO 53/23-07-2026).
    """
    casnos = dz.contributions["casnos"]
    assert casnos["rate"] == Decimal("0.15")
    assert casnos["minimum_annual"] == Decimal("43200")
    assert casnos["maximum_annual"] == Decimal("864000")
    assert casnos["first_year_assiette"] == Decimal("288000")


def test_snmg_is_24000_since_2026(dz):
    """SNMG 24,000/شهر — مرسوم رئاسي 26-01 (JO 1/2026). كان 20,000."""
    assert dz.raw["snmg"]["monthly"] == "24000"
    assert dz.raw["snmg"]["status"] == "verified"


def test_tap_is_zero_and_documented_as_repealed(dz):
    """TAP ملغاة نهائياً (Art. 14 ق.م 2024). مثبّتة بصفر لمنع إعادتها."""
    assert dz.taxes["tap"].rate == Decimal("0")
    assert "ملغاة" in dz.taxes["tap"].note or "حُذفت" in dz.taxes["tap"].note


def test_anade_exemption_structure(dz):
    """3 سنوات، 6 في منطقة ترقية، +2 سنة عن 3 وظائف — والأرضية تبقى."""
    anade = dz.raw["exemptions"]["anade"]
    assert int(anade["months_base"]) == 36
    assert int(anade["months_promotion_zone"]) == 72
    assert int(anade["months_per_three_jobs"]) == 24
    assert anade["minimum_still_due"] is True


def test_discount_benchmarks_are_sourced_not_invented(dz):
    """ثلاثة معدّلات موثّقة — لا 12% مُختلق."""
    from country_pack import discount_benchmarks

    rows = {r["key"]: r for r in discount_benchmarks(dz)}
    assert set(rows) == {"policy", "reference", "leasing"}
    assert rows["policy"]["rate"] == Decimal("0.0250")
    assert rows["reference"]["rate"] == Decimal("0.0574")
    assert rows["leasing"]["rate"] == Decimal("0.1009")
    for r in rows.values():
        assert r["status"] == "verified"
        assert r["as_of"], f"{r['key']}: معدّل بلا تاريخ مرجعي"


def test_dz_day_count_matches_engine_literal(dz):
    """day_count في الحزمة يجب أن يكون من القيم التي يقبلها المحرّك."""
    from fe_engine.inputs import Financing

    allowed = set(Financing.model_fields["day_count"].annotation.__args__)
    assert dz.day_count in allowed


def test_dz_sources_include_official_regulators(dz):
    ids = {s.id for s in dz.sources}
    # الديوان الوطني للإحصائيات + الضرائب + السجل التجاري: الحدّ الأدنى للثقة.
    assert {"ons", "mfdgi", "cnrc"} <= ids


def test_official_sources_are_separated_from_marketplaces(dz):
    official = dz.official_sources()
    assert all(s.is_official for s in official)
    assert len(official) >= 4
    # منصات الإعلانات ليست مصدراً رسمياً — لو صُنِّفت كذلك لضاع التمييز.
    assert not any(s.kind == "marketplace" and s.is_official for s in dz.sources)


# ── الرفض: الجزء المهم ────────────────────────────────────────────────


def test_unverified_rate_blocks_production(tmp_path):
    """حزمة بمعدّل pending يجب أن ترفض الإنتاج."""
    pack_dir = tmp_path / "xx"
    pack_dir.mkdir()
    (pack_dir / "pack.yaml").write_text(
        """
code: XX
name_ar: بلد اختبار
currency: XXX
currency_symbol: X
locale: xx-XX
timezone: UTC
day_count: ACT/365
pack_version: "1.0.0"
verified_at: "2026-01-01"
taxes:
  ifu:
    rate: "0.05"
    status: pending
  ibs:
    rate: "0.19"
    status: verified
  vat:
    rate: "0.19"
    status: verified
""",
        encoding="utf-8",
    )
    pack = load_pack("xx", packs_dir=tmp_path)
    with pytest.raises(PackError, match="لم يُتحقَّق"):
        pack.require_production_ready()


def test_unverified_ceiling_is_not_usable():
    """سقف pending لا يُعاد — None يعني «لا سقف معروف»، لا «سقف صفر»."""
    from country_pack.loader import TaxRule

    rule = TaxRule(
        rate=Decimal("0.05"),
        status="verified",
        ceiling=Decimal("8000000"),
        ceiling_status="pending",
    )
    with pytest.raises(PackError, match="غير مُتحقَّق"):
        rule.require_ceiling_verified("test")


def test_missing_rate_is_an_error(tmp_path):
    pack_dir = tmp_path / "yy"
    pack_dir.mkdir()
    (pack_dir / "pack.yaml").write_text(
        """
code: YY
name_ar: ب
currency: YYY
currency_symbol: Y
locale: yy-YY
timezone: UTC
day_count: ACT/365
pack_version: "1.0.0"
verified_at: "2026-01-01"
taxes:
  ibs:
    rate: "0.19"
    status: verified
""",
        encoding="utf-8",
    )
    pack = load_pack("yy", packs_dir=tmp_path)
    # ifu و vat غائبان ⇒ الإنتاج مرفوض، لا يُفترض معدّل.
    with pytest.raises(PackError, match="مفقود"):
        pack.require_production_ready()


def test_unknown_day_count_rejected(tmp_path):
    pack_dir = tmp_path / "zz"
    pack_dir.mkdir()
    (pack_dir / "pack.yaml").write_text(
        """
code: ZZ
name_ar: ج
currency: ZZZ
currency_symbol: Z
locale: zz-ZZ
timezone: UTC
day_count: ACT/999
pack_version: "1.0.0"
verified_at: "2026-01-01"
taxes:
  ifu: {rate: "0.05", status: verified}
""",
        encoding="utf-8",
    )
    with pytest.raises(PackError, match="day_count"):
        load_pack("zz", packs_dir=tmp_path)


def test_missing_pack_raises(tmp_path):
    with pytest.raises(PackError, match="لا حزمة"):
        load_pack("nowhere", packs_dir=tmp_path)


# ── الشفافية: ما لم يُتحقَّق يُعلَن ─────────────────────────────────────


def test_pending_items_are_reported_not_hidden(dz):
    pending = dz.pending_items()
    # البرامج الحكومية غير مُتحقَّقة — يجب أن تُظهر، لا أن تُخفى.
    assert any("programs." in p for p in pending)
    # لا برنامج مُصنَّف verified وهو في الواقع مجهول.
    for p in dz.programs:
        if p.status == "verified":
            assert p.id not in pending


def test_cnas_has_two_shares_not_one_rate(dz):
    """فرض «rate» واحدة على الضمان الاجتماعي يُنتج رقماً كاذباً."""
    assert "cnas" in dz.contributions
    assert dz.contributions["cnas"]["employer_pct"] == Decimal("0.26")
    assert dz.contributions["cnas"]["employee_pct"] == Decimal("0.09")
    assert "cnas" not in dz.taxes


# ── القارئ المبسّط ──────────────────────────────────────────────────────


def test_parser_handles_nested_and_lists():
    doc = parse_yaml(
        """
a: "1"
b:
  c: hello
  d: null
e:
  - id: x
    trust: high
  - id: y
    trust: low
"""
    )
    assert doc["a"] == "1"
    assert doc["b"]["c"] == "hello"
    assert doc["b"]["d"] is None
    assert [i["id"] for i in doc["e"]] == ["x", "y"]


def test_parser_keeps_numbers_as_text():
    """المال لا يمرّ على float حتى في القارئ."""
    doc = parse_yaml('x: "8000000"')
    assert doc["x"] == "8000000"
    assert isinstance(doc["x"], str)


def test_parser_handles_folded_block():
    doc = parse_yaml(
        """
note: >-
  سطر أول
  سطر ثاني
"""
    )
    assert doc["note"] == "سطر أول سطر ثاني"


def test_parser_ignores_comments():
    doc = parse_yaml(
        """
# تعليق
a: 1   # تعليق بعد قيمة
"""
    )
    assert doc["a"] == "1"
