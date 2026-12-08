"""تحقق تقاطعي مع مرجع مستقل — CI فقط، لا يُستخدم للإنتاج."""
from __future__ import annotations

from decimal import Decimal

import pytest

from fe_engine import compute
from fe_engine.calc import inputs_hash
from fe_engine.verify import reference_irr_annual, reference_npv_monthly

D = Decimal


def test_npv_matches_independent_reference(retail_dz):
    out = compute(retail_dz)
    fcf = [float(r.ebitda - r.tax) for r in out.monthly]
    ref = reference_npv_monthly(float(out.initial_capex), fcf, float(retail_dz.discount_rate_annual))
    assert abs(float(out.npv) - ref) < 1.0  # تفاوت مقبول: Decimal مقابل float


def test_irr_matches_independent_reference(retail_dz):
    out = compute(retail_dz)
    if out.irr is None:
        pytest.skip("لا تقارب")
    flows = [-float(out.initial_capex)] + [float(r.ebitda - r.tax) for r in out.monthly]
    ref = reference_irr_annual(flows)
    assert ref is not None
    assert abs(float(out.irr) - ref) < 1e-4


def test_hash_is_sha256_hex(retail_dz):
    h = inputs_hash(retail_dz)
    assert len(h) == 64 and all(c in "0123456789abcdef" for c in h)
