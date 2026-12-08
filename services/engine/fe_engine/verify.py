"""التحقق التقاطعي — مرجع لا حكم.

لا نستخدم numpy-financial لحساب أي رقم يُعرض للمستخدم. سببان:
  - npf.npv يخصم أول قيمة عند t=0، بينما Excel يخصم تدفق السنة الأولى.
    استخدام npf.npv مباشرة يعطي فرقاً بمقدار سنة كاملة في الخصم.
  - npf.irr يُعيد nan صامتاً عند عدم التقارب (لا استثناء، لا None).

هذه الوحدة تُستخدم في CI فقط للتأكّد أن محرّكنا لا ينحرف عن مرجع مستقل
بأكثر من تفاوت معقول.
"""
from __future__ import annotations

from decimal import Decimal

import numpy as np
import numpy_financial as npf


def reference_npv_monthly(
    capex: float,
    monthly_fcf: list[float],
    annual_rate: float,
) -> float:
    """NPV مرجعي بخصم شهري كسري — مكتوب بـ float ومستقل عن Decimal."""
    if annual_rate == 0:
        return -capex + sum(monthly_fcf)
    total = -capex
    for m, cf in enumerate(monthly_fcf, start=1):
        total += cf / ((1.0 + annual_rate) ** (m / 12.0))
    return total


def reference_irr_annual(flows_periodic: list[float]) -> float | None:
    """IRR مرجعي سنوي من تدفقات شهرية. None إذا لم يتقارب."""
    rate = npf.irr(flows_periodic)
    if rate is None or not np.isfinite(rate) or rate <= -1.0:
        return None
    return (1.0 + float(rate)) ** 12 - 1.0


def assert_close(actual: Decimal, expected: float, tol: float = 1e-6) -> None:
    if abs(float(actual) - expected) > tol:
        raise AssertionError(f"{actual} != {expected} (tol={tol})")
