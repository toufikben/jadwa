"""محرّك الجدوى المالي — حتمي بالكامل.

لا يستورد هذا الحزمة أي مكتبة نماذج لغوية. بوابة CI تتحقّق من ذلك.
نفس المدخلات + نفس engine_version ⇒ نفس المخرجات بايت ببايت.
"""
from fe_engine.amortize import amortization_schedule
from fe_engine.calc import (
    DEFAULT_DISCOUNT_SCENARIOS,
    ENGINE_VERSION,
    compute,
    inputs_hash,
)
from fe_engine.inputs import (
    Capex,
    FinancialInputs,
    Financing,
    OpexFixed,
    OpexVariable,
    Revenue,
    TaxRegime,
    WorkingCapital,
)
from fe_engine.montecarlo import run_monte_carlo
from fe_engine.outputs import (
    DiscountRateRow,
    FinancialOutputs,
    MonteCarloResult,
    MonthlyRow,
    ScenarioResult,
    SensitivityRow,
    StressTest,
)
from fe_engine.scenarios import run_scenarios
from fe_engine.sensitivity import sensitivity_analysis
from fe_engine.taxes import (
    is_in_exemption,
    monthly_tax,
    to_ht,
    vat_embedded,
    vat_monthly,
    year_of,
)

__all__ = [
    "Capex", "FinancialInputs", "Financing", "OpexFixed", "OpexVariable",
    "Revenue", "TaxRegime", "WorkingCapital",
    "DiscountRateRow", "FinancialOutputs", "MonteCarloResult", "MonthlyRow",
    "ScenarioResult", "SensitivityRow", "StressTest",
    "DEFAULT_DISCOUNT_SCENARIOS",
    "compute", "inputs_hash", "ENGINE_VERSION",
    "amortization_schedule",
    "is_in_exemption", "monthly_tax", "to_ht", "vat_embedded", "vat_monthly",
    "year_of",
    "run_monte_carlo", "run_scenarios", "sensitivity_analysis",
]
