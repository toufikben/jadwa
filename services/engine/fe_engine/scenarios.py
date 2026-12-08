"""السيناريوهات الثلاثة — إلزامية، وشدّاتها مُعلنة لا مخفيّة.

القاعدة القاتلة للتصميم: إذا كان السيناريو المتشائم يعطي نقصاً نقدياً مبكراً،
فالمشروع غير ممول كفاية حتى لو كان الأساسي مربحاً.

الشدّات تأتي من `inp.scenarios` (مدخلات المستخدم) لا من ثوابت هنا.
السابق: −40% طلب و−10% سعر و+15% تكلفة كانت مكتوبة في هذا الملف كأنها
حقائق سوقية. لا مصدر لها. الآن تُعرَّف في `FinancialInputs` وتُعرض وتُعدَّل.
"""
from __future__ import annotations

from decimal import Decimal

from fe_engine.inputs import FinancialInputs, OpexVariable, Revenue
from fe_engine.outputs import ScenarioResult


def _shifted(
    inp: FinancialInputs,
    *,
    demand: Decimal,
    price: Decimal,
    cost: Decimal,
) -> FinancialInputs:
    rev: Revenue = inp.revenue.model_copy(
        update={
            "price_per_unit": inp.revenue.price_per_unit * (1 + price),
            "units_month_1": inp.revenue.units_month_1 * (1 + demand),
        }
    )
    var: OpexVariable = inp.opex_variable.model_copy(
        update={
            "unit_cost": inp.opex_variable.unit_cost * (1 + cost),
            "packaging_unit": inp.opex_variable.packaging_unit * (1 + cost),
            "delivery_unit": inp.opex_variable.delivery_unit * (1 + cost),
        }
    )
    return inp.model_copy(update={"revenue": rev, "opex_variable": var})


def run_scenarios(inp: FinancialInputs) -> list[ScenarioResult]:
    from fe_engine.calc import compute

    results: list[ScenarioResult] = []
    for name, demand, price, cost in inp.scenarios.shifts():
        variant = inp if (demand == 0 and price == 0 and cost == 0) else _shifted(
            inp, demand=demand, price=price, cost=cost
        )
        out = compute(variant, with_scenarios=False)
        results.append(
            ScenarioResult(
                name=name,  # type: ignore[arg-type]
                npv=out.npv,
                irr=out.irr,
                payback_month=out.payback_month,
                first_cash_negative_month=out.first_cash_negative_month,
                peak_funding_gap=out.peak_funding_gap,
                dscr_min=out.dscr_min,
                demand_shift_pct=demand,
                price_shift_pct=price,
                cost_shift_pct=cost,
            )
        )
    return results


__all__ = ["run_scenarios"]
