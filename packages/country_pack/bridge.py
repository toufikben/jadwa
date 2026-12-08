"""جسر الحزمة القطرية ← مدخلات المحرّك.

لماذا ملف مستقل في `packages/` لا في `fe_engine/`:
  - بوابة العمارة تمنع المحرّك من استيراد أي شيء خارج قائمته المسموحة.
  - المحرّك يجب أن يبقى قابلاً للتشغيل بمدخلات مُعطاة يدوياً، بلا حزمة.
  - هذا الملف هو الموضع الوحيد الذي يعرف الشكلين معاً. أي انحراف بين أسماء
    مفاتيح الحزمة وحقول `TaxRegime` يظهر هنا مرة واحدة.

الاعتماد على `activity_kind`:
  معدّل IFU ومعدّل IBS **لا يُشتقّان من بعضهما**. بيع السلع: IFU 5%،
  وعند تجاوز السقف IBS 26% لا 19% (التجزئة مستثناة من «إنتاج السلع»).
  لذلك الجدول في الحزمة يحمل الاثنين صراحةً لكل نوع، والجسر يقرأهما معاً.

الاستخدام:
    from country_pack import load_pack, tax_regime_from_pack
    pack = load_pack("dz")
    fields = tax_regime_from_pack(pack, activity_kind="services")
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from country_pack.loader import CountryPack, PackError, TaxRule


def _rule(pack: CountryPack, key: str) -> TaxRule:
    rule = pack.taxes.get(key)
    if rule is None:
        raise PackError(
            f"حزمة {pack.code}: معدّل {key} مفقود. "
            "المحرّك يحتاج معدّلاً صريحاً، لا قيمة افتراضية مخمَّنة."
        )
    return rule


def _num(body: dict[str, Any], key: str, path: str) -> Decimal:
    """قراءة رقم مطلوب من خريطة الحزمة — رفض صريح لا صفر صامت."""
    raw = body.get(key)
    if raw is None:
        raise PackError(f"{path}: مفتاح مطلوب مفقود")
    try:
        return Decimal(str(raw))
    except Exception as exc:  # noqa: BLE001
        raise PackError(f"{path}: ليس رقماً — {raw!r}") from exc


def activity_kinds(pack: CountryPack) -> dict[str, dict[str, Any]]:
    return dict(pack.raw.get("activity_kinds") or {})


def resolve_activity(pack: CountryPack, kind: str) -> dict[str, Any]:
    """يُعيد معدّلات نوع النشاط: (ifu_eligible, ifu_rate, ibs_rate)."""
    table = activity_kinds(pack)
    if not table:
        raise PackError(f"حزمة {pack.code}: جدول activity_kinds مفقود")
    if kind not in table:
        raise PackError(
            f"حزمة {pack.code}: نوع نشاط غير معروف {kind!r}. "
            f"المتاح: {', '.join(sorted(table))}"
        )
    body = table[kind]
    eligible = body.get("ifu_eligible")
    if not isinstance(eligible, bool):
        raise PackError(f"{pack.code}.activity_kinds.{kind}: ifu_eligible يجب bool")
    out: dict[str, Any] = {
        "ifu_eligible": eligible,
        "ifu_rate": _num(body, "ifu_rate", f"activity_kinds.{kind}.ifu_rate"),
        "ibs_rate": _num(body, "ibs_rate", f"activity_kinds.{kind}.ibs_rate"),
    }
    # تجاوزات اختيارية على مستوى النشاط (مقاول ذاتي: سقف 5M وأرضية 10,000).
    if body.get("ifu_ceiling") is not None:
        out["ifu_ceiling"] = _num(body, "ifu_ceiling", f"activity_kinds.{kind}.ifu_ceiling")
    if body.get("ifu_minimum_annual") is not None:
        out["ifu_minimum_annual"] = _num(
            body, "ifu_minimum_annual", f"activity_kinds.{kind}.ifu_minimum_annual"
        )
    return out


def tax_regime_from_pack(
    pack: CountryPack,
    *,
    activity_kind: str = "goods_trade",
    require_verified: bool = True,
    vat_registered: bool = False,
    amounts_are: str = "TTC",
    tax_exemption_months: int = 0,
) -> dict[str, Any]:
    """يُعيد قاموس حقول `TaxRegime` مبنيّاً من الحزمة.

    يُعيد `dict` لا كائن `TaxRegime`: هذا الملف لا يستورد `fe_engine`، ليبقى
    اتجاه الاعتماد `api ← bridge ← {pack, engine}` بلا حلقة.

    النظام (IFU/IBS) يُستنتج من النشاط، لا يُمرَّر:
    نشاط مستثنى من IFU ⇒ النظام الحقيقي إجباري. السماح بغيره رقم كاذب.

    `amounts_are`: هل المبالغ التي أدخلها المستخدم شاملة TVA؟ TTC افتراضاً
    لأن المستخدم يفكّر نقداً. سوء تفسيرها يُبالغ في الإيراد 19% كل شهر.
    """
    ifu = _rule(pack, "ifu")
    ibs = _rule(pack, "ibs")
    vat = _rule(pack, "vat")

    if require_verified:
        ifu.require_verified(f"{pack.code}.taxes.ifu")
        ibs.require_verified(f"{pack.code}.taxes.ibs")
        vat.require_verified(f"{pack.code}.taxes.vat")
        ceiling = ifu.require_ceiling_verified(f"{pack.code}.taxes.ifu.ceiling")
    else:
        ceiling = ifu.ceiling

    # سقف مفقود = لا نعرف متى ينتقل IFU إلى النظام الحقيقي. أي بديل
    # (0 أو ما لا نهاية) يُنتج رقماً ضريبياً كاذباً يبدو معقولاً. نرفض.
    if ceiling is None:
        raise PackError(
            f"حزمة {pack.code}: سقف IFU مفقود. بدونه لا يمكن تحديد متى ينتقل "
            "المكلّف إلى النظام الحقيقي — والحساب بلا سقف يُنتج ضريبة خاطئة."
        )

    ifu_body = (pack.raw.get("taxes") or {}).get("ifu") or {}
    ibs_body = (pack.raw.get("taxes") or {}).get("ibs") or {}
    vat_body = (pack.raw.get("taxes") or {}).get("vat") or {}

    act = resolve_activity(pack, activity_kind)

    regime = "ifu" if act["ifu_eligible"] else "ibs"

    cnas = pack.contributions.get("cnas", {})
    casnos = pack.contributions.get("casnos", {})

    employer = cnas.get("employer_pct")
    if employer is None:
        # 26% ليست «افتراضية معقولة» — هي رقم قانوني. غيابه عطل في الحزمة.
        raise PackError(f"{pack.code}.contributions.cnas.employer_pct مفقود")

    casnos_min = _num(casnos, "minimum_annual", f"{pack.code}.contributions.casnos")

    ifu_rate = act["ifu_rate"] if act["ifu_eligible"] else Decimal("0")
    if ifu_rate == 0 and act["ifu_eligible"]:
        raise PackError(
            f"{pack.code}.activity_kinds.{activity_kind}: نشاط مؤهّل لـIFU بمعدّل صفر "
            "— تناقض. صفر يعني مستثنى، والمؤهّل لا يكون صفراً."
        )

    # السقف والأرضية: عامّان، يُجاوزان بمفتاح النشاط إن وُجد
    # (المقاول الذاتي: 5 ملايين و10,000 لا 8 ملايين و30,000).
    act_ceiling = act.get("ifu_ceiling")
    act_minimum = act.get("ifu_minimum_annual")

    return {
        "regime": regime,
        "activity_kind": activity_kind,
        "ifu_eligible": act["ifu_eligible"],
        "ifu_rate": ifu_rate,
        "ifu_ceiling": act_ceiling if act_ceiling is not None else ceiling,
        "ifu_minimum_annual": act_minimum
        if act_minimum is not None
        else _num(ifu_body, "minimum_annual", "taxes.ifu"),
        "ibs_rate": act["ibs_rate"],
        "ibs_minimum_annual": _num(ibs_body, "minimum_annual", "taxes.ibs"),
        "vat_rate": _num(vat_body, "rate_standard", f"{pack.code}.taxes.vat"),
        "vat_registered": vat_registered,
        "amounts_are": amounts_are,
        "cnas_employer_pct": employer,
        "casnos_annual": casnos_min,
        "casnos_in_opex": True,
        "tax_exemption_months": tax_exemption_months,
        "exemption_keeps_minimum": True,
    }


def discount_benchmarks(pack: CountryPack) -> list[dict[str, Any]]:
    """معدّلات الخصم الموثّقة من الحزمة — بدل رقم واحد مُختلق."""
    body = (pack.raw.get("benchmarks") or {})
    out: list[dict[str, Any]] = []
    for key, label in (
        ("policy_rate", "policy"),
        ("rate_medium_long", "reference"),
        ("rate_leasing", "leasing"),
    ):
        entry = body.get(key)
        if not isinstance(entry, dict):
            continue
        out.append(
            {
                "key": label,
                "rate": _num(entry, "value", f"benchmarks.{key}"),
                "as_of": str(entry.get("as_of") or ""),
                "status": str(entry.get("status") or "pending"),
            }
        )
    return out


def defaults_from_pack(pack: CountryPack) -> dict[str, Any]:
    """القيم الافتراضية العامة — عملة، عدّ الأيام."""
    return {"currency": pack.currency, "day_count": pack.day_count}


__all__ = [
    "activity_kinds",
    "defaults_from_pack",
    "discount_benchmarks",
    "resolve_activity",
    "tax_regime_from_pack",
]
