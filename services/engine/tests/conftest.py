"""تهيئة الاختبارات: مسار الحزمة + حالات مرجعية مشتركة.

الحالات الثلاث هنا **مدخلات مستخدم نموذجية**، لا تنبؤات سوقية: كل رقم فيها
مُقدَّر من كلفة معروفة (إيجار، عتاد، مواد) لا من «متوسط القطاع».

ملاحظة صريحة عن المعنوية: الحالات الثلاث متشائمة عمداً — اثنتان منها
(المقهى والمطبعة) تُظهر NPV سالباً بالافتراضات الافتراضية. هذا مقصود:
الاختبارات تحرس «المحرّك يعلن الحقيقة حتى لو كانت «لا»»، لا أن كل مشروع
يربح. لا تُصحّح الأرقام لتظهر النتيجة موجبة؛ صحّح المدخلات عبر واجهة
المستخدم أو اتركها كما هي.
"""
from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]  # services/engine
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# `packages/` للوحدات المشتركة: country_pack، contracts، intake.
PACKAGES = Path(__file__).resolve().parents[3] / "packages"
if str(PACKAGES) not in sys.path:
    sys.path.insert(0, str(PACKAGES))

from fe_engine import (  # noqa: E402
    Capex,
    Financing,
    FinancialInputs,
    OpexFixed,
    OpexVariable,
    Revenue,
    TaxRegime,
    WorkingCapital,
)

# معدّل الخصم المرجعي: الفائدة المرجعية متوسط/طويل الأجل (نشرة 2026-S2).
# ليس 12% المُختلق الذي كان هنا.
REF_RATE = Decimal("0.0574")


def _retail() -> FinancialInputs:
    """مخبزة حيّ — البليدة. أرقام متسقة داخلياً ومُقدَّرة لا مُختلقة.

    تحقّق الاتساق: إيراد الشهر 1 = 1,900 × 120 = 228,000 دج (TTC، ومكلّف
    IFU معفى من TVA ⇒ لا تحويل). تكلفة متغيّرة = 1,900 × 47 = 89,300.
    مصاريف ثابتة = 45,000 + 60,000×1.26 + 18,000 + 2,000 + 8,000 = 148,600
    (الاشتراك 15,600 داخل الأجور). CASNOS 3,600.
    EBITDA الشهر 1 ≈ −13,500 دج — خسارة في البداية، تتحسّن بالنمو.
    """
    return FinancialInputs(
        horizon_months=60,
        discount_rate_annual=REF_RATE,
        ramp_up_months=3,
        capex=Capex(
            equipment=Decimal("900000"),
            fit_out=Decimal("250000"),
            permits=Decimal("50000"),
            deposit_months=2,
            contingency_pct=Decimal("0.10"),
        ),
        working_capital=WorkingCapital(
            initial_stock=Decimal("120000"),
            cash_buffer_months=1,
        ),
        opex_fixed=OpexFixed(
            rent_month=Decimal("45000"),
            salaries_month=Decimal("60000"),
            utilities_month=Decimal("18000"),
            insurance_year=Decimal("24000"),
            admin_month=Decimal("8000"),
        ),
        opex_variable=OpexVariable(
            unit_cost=Decimal("41"),
            packaging_unit=Decimal("6"),
            commission_pct=Decimal("0"),
        ),
        revenue=Revenue(
            price_per_unit=Decimal("120"),
            units_month_1=Decimal("1900"),
            growth_pct_month=Decimal("0.03"),
            maturity_month=18,
        ),
        financing=Financing(
            own_equity=Decimal("800000"),
            loan_principal=Decimal("600000"),
            annual_rate=Decimal("0.0574"),
            term_months=48,
            grace_months=6,
            day_count="ACT/365",
        ),
        tax=TaxRegime(
            regime="ifu",
            activity_kind="goods_trade",
            ifu_rate=Decimal("0.05"),
            ifu_ceiling=Decimal("8000000"),
            ifu_minimum_annual=Decimal("30000"),
            ibs_rate=Decimal("0.26"),
            casnos_annual=Decimal("43200"),
        ),
    )


def _cafe() -> FinancialInputs:
    """مقهى — وهران. مقياس أكبر، هامش أعلى، عمولة توصيل.

    مقهى/إطعام غير مصنّف ⇒ مستثنى من IFU ⇒ النظام الحقيقي 26% من اليوم
    الأول، ومعفى من TVA فقط لو بقي في IFU (وهو ليس كذلك) ⇒ TVA مفروضة.
    السعر 260 دج TTC ⇒ 218.49 HT عند 19%.
    """
    return FinancialInputs(
        horizon_months=60,
        ramp_up_months=3,
        discount_rate_annual=REF_RATE,
        capex=Capex(
            equipment=Decimal("2200000"),
            fit_out=Decimal("600000"),
            permits=Decimal("80000"),
            deposit_months=3,
        ),
        working_capital=WorkingCapital(
            initial_stock=Decimal("250000"),
            cash_buffer_months=1,
        ),
        opex_fixed=OpexFixed(
            rent_month=Decimal("90000"),
            salaries_month=Decimal("150000"),
            utilities_month=Decimal("45000"),
            insurance_year=Decimal("48000"),
            admin_month=Decimal("15000"),
        ),
        opex_variable=OpexVariable(
            unit_cost=Decimal("95"),
            packaging_unit=Decimal("10"),
            commission_pct=Decimal("0.02"),
        ),
        revenue=Revenue(
            price_per_unit=Decimal("260"),
            units_month_1=Decimal("2400"),
            growth_pct_month=Decimal("0.015"),
            maturity_month=12,
        ),
        financing=Financing(
            own_equity=Decimal("1500000"),
            loan_principal=Decimal("1500000"),
            annual_rate=Decimal("0.0574"),
            term_months=60,
            grace_months=9,
        ),
        tax=TaxRegime(
            regime="ibs",
            activity_kind="other_excluded",
            ifu_eligible=False,
            ibs_rate=Decimal("0.26"),
            vat_registered=True,
            amounts_are="TTC",
            casnos_annual=Decimal("43200"),
        ),
    )


def _print_shop() -> FinancialInputs:
    """خدمات طباعة — الجزائر العاصمة. رأس مال صغير، بلا قرض، هامش جيد.

    معدّات: press رقمي + cutter + binder + تشطيب ≈ 2.2 مليون دج.
    خدمات ⇒ IFU 12% (لا 5%). إيراد النضج = 2,000 × 180 = 360,000 دج/شهر.
    """
    return FinancialInputs(
        horizon_months=60,
        ramp_up_months=2,
        discount_rate_annual=REF_RATE,
        capex=Capex(
            equipment=Decimal("2200000"),
            fit_out=Decimal("200000"),
            permits=Decimal("40000"),
            deposit_months=2,
            contingency_pct=Decimal("0.08"),
        ),
        working_capital=WorkingCapital(
            initial_stock=Decimal("80000"),
            receivable_days=30,
            cash_buffer_months=1,
        ),
        opex_fixed=OpexFixed(
            rent_month=Decimal("45000"),
            salaries_month=Decimal("80000"),
            utilities_month=Decimal("15000"),
            admin_month=Decimal("8000"),
        ),
        opex_variable=OpexVariable(unit_cost=Decimal("60"), packaging_unit=Decimal("10")),
        revenue=Revenue(
            price_per_unit=Decimal("180"),
            units_month_1=Decimal("2000"),
            growth_pct_month=Decimal("0.015"),
            maturity_month=12,
        ),
        financing=Financing(own_equity=Decimal("2900000")),
        tax=TaxRegime(
            regime="ifu",
            activity_kind="services",
            ifu_rate=Decimal("0.12"),
            ifu_ceiling=Decimal("8000000"),
            ifu_minimum_annual=Decimal("30000"),
            ibs_rate=Decimal("0.26"),
            casnos_annual=Decimal("43200"),
        ),
    )


@pytest.fixture
def retail_dz() -> FinancialInputs:
    return _retail()


@pytest.fixture
def cafe_dz() -> FinancialInputs:
    return _cafe()


@pytest.fixture
def print_shop_dz() -> FinancialInputs:
    return _print_shop()
