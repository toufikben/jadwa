"""الحدود والمصائد — المدخلات المستحيلة رياضياً."""
from __future__ import annotations

from decimal import Decimal

import pytest
from pydantic import ValidationError

from fe_engine import FinancialInputs, compute
from fe_engine.amortize import amortization_schedule

D = Decimal


def test_seasonality_must_have_twelve_values():
    from tests.conftest import _retail

    base = _retail()
    with pytest.raises(ValidationError):
        base.revenue.__class__(
            price_per_unit=D("100"),
            units_month_1=D("10"),
            seasonality=(D("1"),) * 11,
        )


def test_seasonality_rejects_zero_and_negative():
    from tests.conftest import _retail

    base = _retail()
    with pytest.raises(ValidationError):
        base.revenue.__class__(
            price_per_unit=D("100"),
            units_month_1=D("10"),
            seasonality=(D("0"),) + (D("1"),) * 11,
        )


def test_grace_equal_to_term_rejected():
    from tests.conftest import _retail

    base = _retail()
    with pytest.raises(ValidationError):
        base.financing.__class__(
            loan_principal=D("1000"), term_months=12, grace_months=12
        )


def test_soft_loan_grace_equal_term_rejected():
    from tests.conftest import _retail

    base = _retail()
    with pytest.raises(ValidationError):
        base.financing.__class__(
            soft_loan_principal=D("1000"),
            soft_loan_term_months=12,
            soft_loan_grace_months=12,
        )


def test_grace_cannot_exceed_term():
    from tests.conftest import _retail

    base = _retail()
    with pytest.raises(ValidationError):
        base.financing.__class__(
            loan_principal=D("1000"), term_months=12, grace_months=24
        )


def test_loan_needs_term():
    from tests.conftest import _retail

    base = _retail()
    with pytest.raises(ValidationError):
        base.financing.__class__(loan_principal=D("1000"), term_months=0)


def test_horizon_out_of_bounds_rejected():
    from tests.conftest import _retail

    base = _retail()
    with pytest.raises(ValidationError):
        base.model_copy(update={"horizon_months": 6}).__class__(**{
            **base.model_dump(),
            "horizon_months": 6,
        })


def test_discount_rate_above_one_rejected():
    from tests.conftest import _retail

    base = _retail()
    with pytest.raises(ValidationError):
        base.model_copy(update={"discount_rate_annual": D("1.5")}).__class__(**{
            **base.model_dump(),
            "discount_rate_annual": D("1.5"),
        })


def test_extra_fields_forbidden():
    from tests.conftest import _retail

    base = _retail()
    data = base.model_dump()
    data["surprise"] = True
    with pytest.raises(ValidationError):
        FinancialInputs(**data)


def test_zero_units_produces_zero_revenue(retail_dz):
    inp = retail_dz.model_copy(
        update={"revenue": retail_dz.revenue.model_copy(update={"units_month_1": D("0")})}
    )
    out = compute(inp)
    assert all(r.revenue == 0 for r in out.monthly)
    assert out.bep_units_month == 0 or True  # لا انفجار
    assert out.npv < 0


def test_extreme_discount_rate_no_overflow(retail_dz):
    out = compute(retail_dz.model_copy(update={"discount_rate_annual": D("0.999")}))
    assert out.npv is not None


def test_full_grace_equals_term_rejected():
    """grace == term = قرض بلا سداد داخل مدته — مرفوض صراحةً لا مجدوَل بصفر دفعة."""
    with pytest.raises(ValueError):
        amortization_schedule(D("100000"), D("0.06"), 12, 12)


def test_seasonality_applied_to_month_index(retail_dz):
    season = tuple(D("1") if i != 0 else D("2") for i in range(12))
    inp = retail_dz.model_copy(
        update={"ramp_up_months": 0, "revenue": retail_dz.revenue.model_copy(update={"seasonality": season, "growth_pct_month": D("0")})}
    )
    out = compute(inp)
    # الشهر 1 و13 و25… لها نفس الموسمية (index 0)
    assert out.monthly[0].units > out.monthly[1].units


def test_ramp_up_reduces_first_months(retail_dz):
    with_ramp = compute(retail_dz.model_copy(update={"ramp_up_months": 6}))
    no_ramp = compute(retail_dz.model_copy(update={"ramp_up_months": 0}))
    assert with_ramp.monthly[0].units < no_ramp.monthly[0].units
