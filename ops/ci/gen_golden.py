"""مُولِّد الحالات الذهبية — يُشغَّل يدوياً عند تغيير المحرّك عن قصد.

الغاية: قفل رقمياً على نتائج محسوبة ومُراجَعة، بحيث أي تغيير غير مقصود في
المحرّك (إعادة هيكلة، "تحسين" خوارزمية، ترقية مكتبة) يُفشل الاختبار فوراً
بدل أن يمرّ صامتاً برقم مختلف قليلاً.

التشغيل:
    python ops/ci/gen_golden.py            # يكتب ../data/golden/*.json
    python ops/ci/gen_golden.py --check    # يتحقّق فقط، لا يكتب (للاستخدام في CI)

قاعدة صارمة: **لا تُولِّد ملفاً ذهبياً جديداً لتُمرِّر اختباراً فاشلاً.**
الفشل يعني أن رقماً تغيّر. افهم السبب أولاً. إن كان التغيير مقصوداً ومراجَعاً
يدوياً، عندها فقط أعد التوليد، واذكر السبب في رسالة الالتزام.
"""
from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # feasibility-engine/
ENGINE = ROOT / "services" / "engine"
GOLDEN_DIR = ROOT / "data" / "golden"

for p in (str(ENGINE), str(ENGINE / "tests")):
    if p not in sys.path:
        sys.path.insert(0, p)

from conftest import _cafe, _print_shop, _retail  # noqa: E402
from fe_engine import FinancialInputs, compute  # noqa: E402
from fe_engine.montecarlo import run_monte_carlo  # noqa: E402
from fe_engine.sensitivity import sensitivity_analysis  # noqa: E402

# الحالات المرجعية: ثلاثة نماذج أعمال جزائرية مختلفة بنيوياً.
# كل حالة تُغطّي مساراً مختلفاً في المحرّك:
#   bakery → IFU + قرض بإمهال + هامش رقيق + استرداد طويل
#   cafe   → IBS + VAT + عمولة توصيل + سقف تمويل ضخم
#   print  → IFU + بلا قرض + دورة رأس مال قصيرة
CASES: dict[str, tuple[str, FinancialInputs]] = {
    "bakery_blida": ("مخبزة حيّ — البليدة | IFU، قرض 600 ألف بإمهال 6 أشهر", _retail()),
    "cafe_oran": ("مقهى — وهران | IBS، عمولة توصيل 2%، قرض 1.5 مليون", _cafe()),
    "print_algiers": ("مطبعة رقمية — الجزائر العاصمة | IFU، بلا قرض", _print_shop()),
}


def _dec(x: Decimal | None) -> str | None:
    """Decimal → نص ثابت. لا float، لا تقريب مزدوج."""
    return None if x is None else format(x, "f")


def snapshot(inp: FinancialInputs) -> dict:
    out = compute(inp, with_scenarios=True)
    # 2,000 = السقف المعلن في العقد. نولّد عند السقف كي يقفل الرقم الذهبي
    # أسوأ حالة مقبولة، لا حالة أسرع وأقلّ تمثيلاً.
    mc = run_monte_carlo(inp, iterations=2_000, seed=42)
    sens = sensitivity_analysis(inp)

    return {
        "_meta": {
            "engine_version": out.engine_version,
            "schema_version": out.schema_version,
            "note": (
                "أرقام محسوبة بالمحرّك ومراجَعة يدوياً للعقلانية. "
                "أي انحراف عنها تفشل اختباراته."
            ),
        },
        "inputs": inp.model_dump(mode="json"),
        "expected": {
            "inputs_hash": out.inputs_hash,
            "npv": _dec(out.npv),
            "irr": _dec(out.irr),
            "irr_note": out.irr_note,
            "payback_month": out.payback_month,
            "bep_units_month": _dec(out.bep_units_month),
            "bep_value_month": _dec(out.bep_value_month),
            "dscr_min": _dec(out.dscr_min),
            "gross_margin_pct": _dec(out.gross_margin_pct),
            "runway_months": _dec(out.runway_months),
            "first_cash_negative_month": out.first_cash_negative_month,
            "peak_funding_gap": _dec(out.peak_funding_gap),
            "initial_capex": _dec(out.initial_capex),
            "working_capital_need": _dec(out.working_capital_need),
            "ifu_exit_year": out.ifu_exit_year,
            "warnings": [
                {
                    "code": w.code,
                    "severity": w.severity,
                    "message_ar": w.message_ar,
                    "field": w.field,
                }
                for w in out.warnings
            ],
            "scenarios": [
                {
                    "name": s.name,
                    "npv": _dec(s.npv),
                    "irr": _dec(s.irr),
                    "payback_month": s.payback_month,
                    "dscr_min": _dec(s.dscr_min),
                    "peak_funding_gap": _dec(s.peak_funding_gap),
                    "price_shift_pct": _dec(s.price_shift_pct),
                    "demand_shift_pct": _dec(s.demand_shift_pct),
                    "cost_shift_pct": _dec(s.cost_shift_pct),
                }
                for s in out.scenarios
            ],
            "monte_carlo": {
                "iterations": mc.iterations,
                "seed": mc.seed,
                # الأسماء الجديدة: نسبة من سيناريوهات عرّفها المستخدم، لا «احتمال».
                "share_of_scenarios_positive": _dec(mc.share_of_scenarios_positive),
                "share_with_cash_shortfall": _dec(mc.share_with_cash_shortfall),
                "price_range_pct": _dec(mc.price_range_pct),
                "demand_range_pct": _dec(mc.demand_range_pct),
                "cost_range_pct": _dec(mc.cost_range_pct),
                "npv_p5": _dec(mc.npv_p5),
                "npv_p50": _dec(mc.npv_p50),
                "npv_p95": _dec(mc.npv_p95),
            },
            "sensitivity": [
                {
                    "variable": r.variable,
                    "npv_low": _dec(r.npv_low),
                    "npv_high": _dec(r.npv_high),
                    "swing_pct": _dec(r.swing_pct),
                    "delta_pct": _dec(r.delta_pct),
                }
                for r in sens
            ],
            # عيّنة من الصفوف الشهرية — تكتشف انحراف الجدول لا الملخّص فقط.
            "monthly_sample": {
                "m1": _row(out.monthly[0]),
                "m12": _row(out.monthly[11]),
                "m_last": _row(out.monthly[-1]),
            },
            "totals": {
                "revenue_sum": _dec(sum((r.revenue for r in out.monthly), Decimal(0))),
                "ebitda_sum": _dec(sum((r.ebitda for r in out.monthly), Decimal(0))),
                "tax_sum": _dec(sum((r.tax for r in out.monthly), Decimal(0))),
                "debt_service_sum": _dec(
                    sum((r.debt_service for r in out.monthly), Decimal(0))
                ),
            },
        },
    }


def _row(r) -> dict:
    return {
        "month": r.month,
        "units": _dec(r.units),
        "revenue": _dec(r.revenue),
        "cogs": _dec(r.cogs),
        "opex": _dec(r.opex),
        "ebitda": _dec(r.ebitda),
        "tax": _dec(r.tax),
        "debt_service": _dec(r.debt_service),
        "cumulative_cash": _dec(r.cumulative_cash),
    }


def main(argv: list[str]) -> int:
    check_only = "--check" in argv
    GOLDEN_DIR.mkdir(parents=True, exist_ok=True)
    failures: list[str] = []

    for slug, (title, inputs) in CASES.items():
        path = GOLDEN_DIR / f"case_{slug}.dz.json"
        payload = snapshot(inputs)
        payload["_meta"]["title"] = title
        payload["_meta"]["slug"] = slug

        if check_only:
            if not path.exists():
                failures.append(f"{path.name}: غائب — شغّل المُولِّد")
                continue
            existing = json.loads(path.read_text(encoding="utf-8"))
            if existing.get("expected") != payload["expected"]:
                failures.append(f"{path.name}: الأرقام تغيّرت عن القفل الذهبي")
            continue

        path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        print(f"✓ {path.name}")

    if failures:
        print("\nفشل التحقّق الذهبي:")
        for f in failures:
            print("  ✗", f)
        return 1

    if check_only:
        print(f"✓ {len(CASES)} حالة ذهبية مطابقة")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
