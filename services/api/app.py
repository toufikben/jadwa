"""خدمة الجدوى — FastAPI.

الفصل الصارم:
  - `fe_engine` يحسب. لا يعرف HTTP، لا يعرف JSON، لا يعرف الحزمة القطرية.
  - هذه الخدمة تُترجم: مدخلات HTTP ← مدخلات المحرّك ← مخرجات HTTP.
  - لا سطر حسابي واحد هنا. كل رقم يأتي من المحرّك.

لماذا لا يُعاد `p_npv_positive` وحده أبداً: ADR-0003. يُعاد فقط داخل كائن
`monte_carlo` مع `disclaimer_ar` ملاصق — لا يمكن للواجهة فصله.
"""
from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from typing import Final

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from contracts.schemas import (
    ComputeRequest,
    ComputeResponse,
    ExtractedValue,
    HeadlineOut,
    HealthOut,
    IntakeConflict,
    IntakeRequest,
    IntakeResponse,
    MonteCarloOut,
    MonthlyRowOut,
    PackInfoOut,
    ScenarioOut,
    SensitivityOut,
    StressOut,
    WarningOut,
)
from fe_engine import ENGINE_VERSION, compute
from fe_engine.inputs import FinancialInputs
from fe_engine.montecarlo import run_monte_carlo
from fe_engine.sensitivity import sensitivity_analysis

# ── الحزم القطرية ──────────────────────────────────────────────────────

def _pack_loader():
    """استيراد مؤجَّل: خدمة API لا يجب أن تسقط لأن مجلد الحزم ناقص."""
    import sys

    root = Path(__file__).resolve().parents[2]
    pkgs = str(root / "packages")
    if pkgs not in sys.path:
        sys.path.insert(0, pkgs)
    from country_pack import (  # noqa: PLC0415
        available_packs,
        load_pack,
        tax_regime_from_pack,
    )

    return load_pack, available_packs, tax_regime_from_pack


def _load_dz_pack():
    load_pack, _, _ = _pack_loader()
    return load_pack("dz")


def _tax_from_pack(
    activity_kind: str = "goods_trade",
    *,
    vat_registered: bool = False,
    amounts_are: str = "TTC",
    tax_exemption_months: int = 0,
) -> dict:
    """معدّلات الضرائب من الحزمة القطرية — لا من افتراضيات المحرّك.

    المحرّك يبقى قابلاً للتشغيل بلا حزمة. الخدمة هي التي تعرف المستخدم جزائري.

    `activity_kind` يحدّد النظام والمعدّلين معاً: نشاط مستثنى من IFU ⇒
    النظام الحقيقي إجبارياً. تمرير `declared` (كما كان) كان يسمح لمستخدم
    باختيار IFU لنشاط محظور قانوناً.
    """
    _, _, tax_regime_from_pack = _pack_loader()
    return tax_regime_from_pack(
        _load_dz_pack(),
        activity_kind=activity_kind,
        vat_registered=vat_registered,
        amounts_are=amounts_are,
        tax_exemption_months=tax_exemption_months,
    )


app = FastAPI(
    title="محرّك الجدوى — الجزائر",
    version=ENGINE_VERSION,
    description=(
        "محرّك حسابي حتمي لتقييم جدوى المشاريع. "
        "لا يستخدم أي نموذج لغوي في الحساب، ولا يُعرض «احتمال نجاح»."
    ),
)

# التطبيق سطح مكتبي محلي (Tauri) — الأصل محلي لا عام.
# لا نُثبّت أرقام منافذ: `vite` يقفز إلى منفذ آخر إن كان 5173 مشغولاً، و`preview`
# يستخدم 4173 افتراضياً. قائمة ثابتة تجعل الواجهة تفشل بصمت بخطأ CORS لا يظهر
# للمستخدم («تعذّر الاتصال») بينما السبب أن المنفذ غير مسموح.
# القاعدة: أي مضيف محلي، أي منفذ — ولا أصل عام واحد.
_LOCAL_ORIGIN_RE = (
    r"^https?://(localhost|127\.0\.0\.1|\[::1\])(:\d{2,5})?$"
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "tauri://localhost",
        "http://tauri.localhost",
    ],
    allow_origin_regex=_LOCAL_ORIGIN_RE,
    allow_methods=["GET", "POST"],
    allow_headers=["content-type"],
)


# ── التحذيرات ──────────────────────────────────────────────────────────
# المحرّك يُصدر `EngineWarning` برمز ثابت. لا مطابقة نصوص هنا.
# كان هنا جدول `_WARNING_RULES` يطابق سلاسل حرّة؛ تغيير كلمة في صياغة
# تحذير كان يُسقط تصنيفه بصمت، ونمط واحد لم يعد يطابق النصّ أصلاً.


# ── المسارات ────────────────────────────────────────────────────────────

# الحقول التي يحتاجها المحرّك ولا يمكن حساب جدوى حقيقية بدونها.
# الترتيب مقصود: ما يحدّد الجواب أولاً. الإيجار قبل التأمين لأن الإيجار
# قد يقلب NPV، والتأمين يحرّكه قليلاً.
INTAKE_REQUIRED_FIELDS: Final = [
    "capex",
    "price_per_unit",
    "unit_cost",
    "units_month",
    "rent_month",
    "salaries_month",
]


@app.get("/health", response_model=HealthOut)
def health() -> HealthOut:
    try:
        _, available, _ = _pack_loader()
        packs = available()
        status = "ok" if "DZ" in packs else "degraded"
        detail = "" if status == "ok" else "حزمة DZ غير موجودة — الحسابات ستعمل بمعدّلات المحرّك الافتراضية."
    except Exception as exc:  # noqa: BLE001
        packs, status, detail = [], "degraded", f"تعذّر تحميل الحزم: {exc}"
    return HealthOut(
        status=status,  # type: ignore[arg-type]
        engine_version=ENGINE_VERSION,
        packs=packs,
        detail_ar=detail,
    )


@app.get("/packs/dz", response_model=PackInfoOut)
def pack_info() -> PackInfoOut:
    try:
        pack = _load_dz_pack()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=f"حزمة DZ غير متاحة: {exc}") from exc

    return PackInfoOut(
        code=pack.code,
        name_ar=pack.name_ar,
        currency=pack.currency,
        currency_symbol=pack.currency_symbol,
        locale=pack.locale,
        timezone=pack.timezone,
        day_count=pack.day_count,
        pack_version=pack.pack_version,
        verified_at=pack.verified_at,
        # معدّل قد يكون None (IFU معدّلاته في activity_kinds) — نُعلنها كذلك
        # بدل تمثيلها بصفر، لأن صفراً يُقرأ «معفى» وهو ليس كذلك.
        tax_rates={k: (format(v.rate, "f") if v.rate is not None else "") for k, v in pack.taxes.items()},
        contribution_rates={
            k: {kk: format(vv, "f") for kk, vv in v.items()}
            for k, v in pack.contributions.items()
        },
        pending_verifications=pack.pending_items(),
        official_sources=[
            {"id": s.id, "name": s.name, "url": s.url or "", "kind": s.kind}
            for s in pack.official_sources()
        ],
    )


@app.post("/intake", response_model=IntakeResponse)
def intake_endpoint(req: IntakeRequest) -> IntakeResponse:
    """يستخلص أرقاماً من نصّ المستخدم — كل رقم مُقيَّد باقتباسه الحرفي.

    لماذا لا يقترح أرقاماً:
        المساعد الذي يقترح «إيجار 60,000 دج» لمشروع في تلمسان يُنتج رقماً من
        لا مكان، ثم يُحسب، ثم يخرج تقرير يبدو رسمياً. ADR-0004 يمنع ذلك:
        القيمة إمّا مُتحقَّقة أو غائبة، ولا شيء بينهما.

    لماذا 422 عند فشل الحارس:
        فشل الحارس يعني خللاً برمجياً في المستخلِص — قيمة لم تُشتق من نصّها.
        إرجاع نتيجة جزئية يُخفي العيب. السقوط الصريح هو الإشارة الصحيحة.

    الحقول الغائبة تُعلَن ولا تُملأ: `missing_fields` يقول للمستخدم بالضبط
    ما يحتاج إدخاله يدوياً — لا يُخمَّن له.
    """
    from intake import UnverifiedNumber, extract_verified

    try:
        values = extract_verified(req.text)
    except UnverifiedNumber as exc:
        # عيب في المستخلِص نفسه، لا في مدخل المستخدم.
        raise HTTPException(
            status_code=500,
            detail=f"فشل التحقّق الداخلي — قيمة بلا اقتباس صالح: {exc}",
        ) from exc

    covered = sorted({v.field for v in values if v.field})
    missing = [f for f in INTAKE_REQUIRED_FIELDS if f not in covered]

    # تعارض: حقل واحد بقيمتين مختلفتين. لا نختار واحدة بصمت — نُعلنه.
    by_field: dict[str, list] = {}
    for v in values:
        if v.field:
            by_field.setdefault(v.field, []).append(v)
    conflicts: list[IntakeConflict] = []
    for field_name, group in by_field.items():
        distinct = {v.value for v in group}
        if len(distinct) > 1:
            conflicts.append(
                IntakeConflict(
                    field=field_name,
                    label_ar=group[0].label_ar,
                    values=[v.value for v in group],
                    quotes=[v.quote for v in group],
                )
            )
    conflicts.sort(key=lambda c: c.field)

    if conflicts:
        names = "، ".join(f"{c.label_ar or c.field}" for c in conflicts)
        note = (
            f"استُخرج {len(values)} رقماً. تنبيه: أكثر من رقم لـ{names} — "
            "حدّد أيّها الصحيح. لم يُختر واحدٌ نيابةً عنك."
        )
    elif values:
        note = (
            f"استُخرج {len(values)} رقماً من نصّك، كلٌّ منها مرفق بالاقتباس الذي "
            "جاء منه. راجعها قبل الحساب: القيمة التي لم تكتبها لا تظهر هنا."
        )
    else:
        note = (
            "لم يُعثر على أي رقم في النصّ. أضف الأرقام كما تعرفها "
            "(مثال: «الإيجار 45 ألف، الفرن 900 ألف، سعر البيع 10 دج»)."
        )

    return IntakeResponse(
        values=[
            ExtractedValue(
                value=v.value,
                quote=v.quote,
                start=v.start,
                end=v.end,
                field=v.field,
                label_ar=v.label_ar,
                is_plausible=v.is_plausible,
            )
            for v in values
        ],
        covered_fields=covered,
        missing_fields=missing,
        conflicts=conflicts,
        note_ar=note,
    )


@app.post("/compute", response_model=ComputeResponse)
def compute_endpoint(req: ComputeRequest) -> ComputeResponse:
    """الحساب الكامل. كل رقم هنا من e_engine، لا حساب محلي.

    الضرائب: افتراضياً تُبنى من الحزمة القطرية، لا من قيم الطلب. المستخدم
    لا يجب أن يعرف معدّل IBS ليحصل على حساب صحيح. use_country_pack_tax=False
    موجود للتشخيص فقط.
    """
    pack_version: str | None = None
    pending: list[str] = []

    try:
        pack = _load_dz_pack()
        pack_version = pack.pack_version
        pending = pack.pending_items()
    except Exception:  # noqa: BLE001
        pending = ["country_pack:dz غير متاح — تعذّر إعلان حالة التحقّق"]

    inputs = req.inputs
    if req.use_country_pack_tax:
        # الأولوية: حقل الطلب إن مُرّر، وإلا ما في `inputs.tax`.
        # الخطأ السابق: الجسر كان يُنادى بـ`goods_trade` ثابتاً فتٌحسب الخدمات
        # 5% بدل 12%، ويُمنع BTPH من النظام الحقيقي الإجباري.
        activity_kind = (
            req.activity_kind if req.activity_kind is not None
            else req.inputs.tax.activity_kind
        )
        vat_registered = (
            req.vat_registered if req.vat_registered is not None
            else req.inputs.tax.vat_registered
        )
        amounts_are = (
            req.amounts_are if req.amounts_are is not None
            else req.inputs.tax.amounts_are
        )
        exemption = (
            req.tax_exemption_months if req.tax_exemption_months is not None
            else req.inputs.tax.tax_exemption_months
        )
        try:
            # require_production_ready يرفع إن كان أي معدّل أساسي pending.
            # لا نسقط إلى الافتراضيات صامتين: رقم ضريبي مخمَّن أسوأ من خطأ.
            _load_dz_pack().require_production_ready()
            fields = _tax_from_pack(
                activity_kind,
                vat_registered=vat_registered,
                amounts_are=amounts_are,
                tax_exemption_months=exemption,
            )
            inputs = FinancialInputs(**{**req.inputs.model_dump(), "tax": fields})
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(
                status_code=503,
                detail=f"تعذّر بناء المعدّلات الضريبية من الحزمة القطرية: {exc}",
            ) from exc

    out = compute(inputs, with_scenarios=req.with_scenarios)

    mc: MonteCarloOut | None = None
    if req.with_monte_carlo:
        raw = run_monte_carlo(
            inputs,
            iterations=req.monte_carlo_iterations,
            seed=req.monte_carlo_seed,
            price_range_pct=req.monte_carlo_price_range_pct,
            demand_range_pct=req.monte_carlo_demand_range_pct,
            cost_range_pct=req.monte_carlo_cost_range_pct,
        )
        mc = MonteCarloOut(
            iterations=raw.iterations,
            seed=raw.seed,
            share_of_scenarios_positive=raw.share_of_scenarios_positive,
            share_with_cash_shortfall=raw.share_with_cash_shortfall,
            npv_p5=raw.npv_p5,
            npv_p25=raw.npv_p25,
            npv_p50=raw.npv_p50,
            npv_p75=raw.npv_p75,
            npv_p95=raw.npv_p95,
            price_range_pct=raw.price_range_pct,
            demand_range_pct=raw.demand_range_pct,
            cost_range_pct=raw.cost_range_pct,
            disclaimer_ar=raw.disclaimer_ar,
        )

    sens: list[SensitivityOut] = []
    if req.with_sensitivity:
        sens = [
            SensitivityOut(
                variable=r.variable,
                label_ar=r.label_ar,
                npv_low=r.npv_low,
                npv_high=r.npv_high,
                impact=r.impact,
                swing_pct=r.swing_pct,
                delta_pct=r.delta_pct,
            )
            for r in sensitivity_analysis(inputs)
        ]

    warnings = [
        WarningOut(
            code=w.code,
            severity=w.severity,
            message_ar=w.message_ar,
            field=w.field,
        )
        for w in out.warnings
    ]

    return ComputeResponse(
        schema_version=out.schema_version,
        engine_version=out.engine_version,
        inputs_hash=out.inputs_hash,
        country=out.country,
        currency=out.currency,
        horizon_months=out.horizon_months,
        discount_rate_annual=out.discount_rate_annual,
        headline=HeadlineOut(
            npv=out.npv,
            irr=out.irr,
            irr_note=out.irr_note,
            payback_month=out.payback_month,
            initial_capex=out.initial_capex,
            working_capital_need=out.working_capital_need,
            bep_units_month=out.bep_units_month,
            bep_value_month=out.bep_value_month,
            safety_margin_pct=out.safety_margin_pct,
            stress=(
                StressOut(
                    bep_units=out.stress.bep_units,
                    avg_units=out.stress.avg_units,
                    tolerance_pct=out.stress.tolerance_pct,
                    verdict=out.stress.verdict,
                )
                if out.stress
                else None
            ),
            dscr_min=out.dscr_min,
            gross_margin_pct=out.gross_margin_pct,
            runway_months=out.runway_months,
            first_cash_negative_month=out.first_cash_negative_month,
            peak_funding_gap=out.peak_funding_gap,
            ifu_exit_year=out.ifu_exit_year,
        ),
        monthly=[MonthlyRowOut(**r.model_dump()) for r in out.monthly],
        scenarios=[
            ScenarioOut(
                name=s.name,
                npv=s.npv,
                irr=s.irr,
                payback_month=s.payback_month,
                first_cash_negative_month=s.first_cash_negative_month,
                peak_funding_gap=s.peak_funding_gap,
                dscr_min=s.dscr_min,
                demand_shift_pct=s.demand_shift_pct,
                price_shift_pct=s.price_shift_pct,
                cost_shift_pct=s.cost_shift_pct,
            )
            for s in out.scenarios
        ],
        monte_carlo=mc,
        sensitivity=sens,
        warnings=warnings,
        pack_version=pack_version,
        pending_verifications=pending,
    )
