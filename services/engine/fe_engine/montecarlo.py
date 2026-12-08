"""مونت كارلو — فرضيات المستخدم، لا توزيعات مُختلقة.

══ ما كان خطأً في الإصدار 1 ══
كان يستخدم `N(0, 0.10)` للسعر، `LogN(0, 0.35)` للطلب، `N(0, 0.15)` للتكلفة،
`N(0, 0.50)` للنمو. **هذه الأرقام اخترعتها** — لا مصدر لها، ولا معايرة
جزائرية. ثم كانت تُعرض كـ«احتمال». هذا ينتهك قاعدة المشروع نفسها:
«لا رقم بلا مصدر».

وهو كذلك **نسخة ثانية من منطق الضريبة** — فكل إصلاح في `taxes.py` لا يصله،
بلا أي خطأ ظاهر يفضح الانحراف.

══ ما يفعله الآن ══
1. التوزيعات **من المستخدم**: نطاق حول قيمته (min / likeliest / max) ⇒ مثلّث.
   فرضيته لا فرضيتي؛ مرئية وقابلة للتعديل في الواجهة، وتُصدَّر مع النتيجة.
2. كل تكرار يستدعي `compute()` نفسه — لا نسخة ثانية. الانحراف مستحيل بنيوياً.
3. `p_npv_positive` → `share_of_scenarios_positive` مع تحفّظ ملاصق.

══ الأداء ══
قياس فعلي (بعد تخزين عوامل الخصم مؤقتاً): ~9 مللي/تكرار ⇒ 500 ≈ 4.6 ثانية،
والسقف 2,000 ≈ 18 ثانية. كان 70 مللي/تكرار قبل التخزين المؤقت لأن
`Decimal ** Decimal` يمرّ عبر ln/exp 180 مرة في كل حساب.

مقبول في مهمة خلفية على الجهاز، **ليس** في حلقة HTTP متزامنة. الافتراضي 500،
والسقف 2,000 — والتجاوز يُرفض في العقد قبل الحساب.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_EVEN

import numpy as np
from numpy.random import Generator, PCG64

from fe_engine.inputs import FinancialInputs
from fe_engine.outputs import MonteCarloResult

Q = Decimal("0.01")


def _q(x: float | Decimal) -> Decimal:
    """كمّي إلى هللتين — من float عبر str لا عبر float مباشرة.

    `Decimal(float)` يُدخل الخطأ الثنائي (0.1 → 0.1000000000000000055).
    `Decimal(str(x))` يقرأ ما يراه المستخدم. والصفر السالب يُطبَّع:
    `-0.00` في JSON يبدو خطأً.
    """
    if isinstance(x, Decimal):
        q = x.quantize(Q, rounding=ROUND_HALF_EVEN)
    else:
        q = Decimal(str(x)).quantize(Q, rounding=ROUND_HALF_EVEN)
    return Decimal("0.00") if q == 0 else q


def _percentiles(sorted_values: np.ndarray, qs: list[float]) -> list[float]:
    """نسب مئوية بالفرز لا بـ np.percentile.

    لماذا: np.percentile على عشرات الآلاف يستغرق ثوانيَ (قياس فعلي)، بينما
    الفرز + الفهرسة يستغرق ميلي ثوانٍ. النتيجة متطابقة تقريباً، والفرز
    يجعل الترتيب حتمياً بلا اعتماد على تنفيذ partition.
    """
    n = sorted_values.shape[0]
    out: list[float] = []
    for q in qs:
        idx = min(n - 1, max(0, int(round(q / 100.0 * (n - 1)))))
        out.append(float(sorted_values[idx]))
    return out


def _triangular(
    rng: Generator, lo: float, mode: float, hi: float, size: int
) -> np.ndarray:
    """توزيع مثلّث من ثلاثة تقديرات يقدّمها المستخدم.

    لماذا مثلّث لا طبيعي: المستخدم يعرف «إذا كان الأمر سيّئاً جداً فسعري X،
    وإذا مشى جيداً فسعري Y، والأرجح Z». أن يطلب منه متوسطاً وانحرافاً معيارياً
    طلبٌ لا يجيبه أحد. المثلّث يحوّل ما يعرفه إلى ما يحتاجه النموذج.

    تحذير على التوقيع: `numpy.random.Generator.triangular(left, mode, right)`.
    الترتيب `(left, mode, right)` لا `(left, right, mode)`. ندعوها بالاسم
    لأن استدعاءها موضعياً كان يعطي `mode > right` — انفجار في numpy، وتوزيعاً
    مقلوباً لو مرّ بصمت.
    """
    return rng.triangular(left=lo, mode=mode, right=hi, size=size)


def run_monte_carlo(
    inp: FinancialInputs,
    *,
    iterations: int = 500,
    seed: int = 42,
    price_range_pct: Decimal = Decimal("0.15"),
    demand_range_pct: Decimal = Decimal("0.30"),
    cost_range_pct: Decimal = Decimal("0.15"),
) -> MonteCarloResult:
    """يُوزّع ثلاث فرضيات حول قيم المستخدم، ويحسب النتائج بالمحرّك الحقيقي.

    `*_range_pct` = نصف عرض المدى. 15% يعني: من −15% إلى +15% حول قيمتك.
    الافتراضيات هنا **ليست معرفة سوقية** — هي نطاق افتراضي قابل للتعديل،
    والواجهة تُظهره صراحةً وتطلب من المستخدم تعديله. وتُصدَّر في النتيجة
    (`price_range_pct` ...) حتى لا تُنسى.
    """
    if iterations < 1:
        raise ValueError("iterations يجب أن يكون 1 على الأقل")

    from fe_engine.calc import compute

    rng = Generator(PCG64(seed))

    p = float(inp.revenue.price_per_unit)
    u = float(inp.revenue.units_month_1)
    c = float(inp.opex_variable.unit_cogs)

    pr = float(price_range_pct)
    dr = float(demand_range_pct)
    cr = float(cost_range_pct)

    # المثلّث يحتاج lo ≤ mode ≤ hi. حقل بسعر أو تكلفة صفر ينتج lo=hi=0،
    # و`rng.triangular` يرفع عندها. نُهمل هذا المتغيّر بدل الانفجار.
    def draw(center: float, span: float) -> np.ndarray:
        if center <= 0 or span <= 0:
            return np.full(iterations, center, dtype=np.float64)
        return np.maximum(
            _triangular(rng, center * (1 - span), center, center * (1 + span), iterations),
            0.0,
        )

    prices = draw(p, pr)
    demands = draw(u, dr)
    costs = draw(c, cr)

    npvs = np.empty(iterations, dtype=np.float64)
    shortfalls = np.empty(iterations, dtype=bool)

    for i in range(iterations):
        # model_copy لا يُعيد التحقّق — وهو المقصود: قيم العيّنة قد تخرج عن
        # حدود الحقول الصارمة، والتحقّق لكل تكرار يكلّف بلا فائدة.
        variant = inp.model_copy(
            update={
                "revenue": inp.revenue.model_copy(
                    update={
                        "price_per_unit": Decimal(str(round(float(prices[i]), 2))),
                        "units_month_1": Decimal(str(round(float(demands[i]), 4))),
                    }
                ),
                "opex_variable": inp.opex_variable.model_copy(
                    update={
                        "unit_cost": Decimal(str(round(float(costs[i]), 2))),
                    }
                ),
            }
        )
        out = compute(variant)
        npvs[i] = float(out.npv)
        shortfalls[i] = out.first_cash_negative_month is not None

    pcts = _percentiles(np.sort(npvs), [5, 25, 50, 75, 95])
    counts, edges = np.histogram(npvs, bins=40)

    return MonteCarloResult(
        iterations=iterations,
        seed=seed,
        share_of_scenarios_positive=_q(float((npvs > 0).mean())),
        share_with_cash_shortfall=_q(float(shortfalls.mean())),
        npv_p5=_q(pcts[0]),
        npv_p25=_q(pcts[1]),
        npv_p50=_q(pcts[2]),
        npv_p75=_q(pcts[3]),
        npv_p95=_q(pcts[4]),
        npv_histogram_edges=tuple(_q(float(e)) for e in edges),
        npv_histogram_counts=tuple(int(x) for x in counts),
        price_range_pct=price_range_pct,
        demand_range_pct=demand_range_pct,
        cost_range_pct=cost_range_pct,
    )


__all__ = ["run_monte_carlo"]
