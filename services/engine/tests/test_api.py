"""اختبارات خدمة API — تحرس الفصل بين الحساب والعرض.

السؤال ليس «هل يُعيد 200» بل:
  - هل كل رقم في الاستجابة يأتي من المحرّك فعلاً (لا حساب محلي)؟
  - هل `p_npv_positive` لا يظهر أبداً بلا تحفّظ ملاصق؟ (ADR-0003)
  - هل التحذيرات قابلة للترجمة والربط بحقل؟
  - هل طلب غير معروف الحقول يُرفض، لا يُتجاهل؟
"""
from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[3]  # feasibility-engine/
for p in (ROOT / "services/engine", ROOT / "packages", ROOT / "services/api",
          ROOT / "services/engine/tests"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from app import app  # noqa: E402
from conftest import _cafe, _print_shop, _retail  # noqa: E402
from contracts.schemas import CaseMeta, ComputeRequest  # noqa: E402


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


def _req(inputs, **kw) -> dict:
    req = ComputeRequest(
        case=CaseMeta(title="حالة اختبار", sector="مخبز", wilaya="البليدة"),
        inputs=inputs,
        **kw,
    )
    return req.model_dump(mode="json")


# ── الصحة والحزمة ──────────────────────────────────────────────────────


def test_health_ok_with_pack(client):
    j = client.get("/health").json()
    assert j["status"] == "ok"
    assert "DZ" in j["packs"]
    assert j["engine_version"]


def test_pack_info_exposes_rates_and_pending(client):
    j = client.get("/packs/dz").json()
    assert j["code"] == "DZ" and j["currency"] == "DZD"
    # قاعدة IBS تحمل أعلى المعدّلات (26%) للعرض — المعدّل الفعلي بالنشاط.
    assert j["tax_rates"]["ibs"] == "0.26"
    # IFU بلا معدّل مفرد عمداً: معدّلاته في activity_kinds.
    assert j["tax_rates"]["ifu"] == ""
    assert j["tax_rates"]["vat"] == "0.19"
    # ما لم يُتحقَّق يُعلَن — لا يُخفى.
    assert j["pending_verifications"]
    assert any(s["kind"].startswith("official") for s in j["official_sources"])


# ── الحساب: تطابق مع المحرّك ───────────────────────────────────────────


def test_compute_matches_engine_exactly(client):
    """أهم اختبار: الاستجابة = المحرّك. لا انحراف ولو بقرش."""
    from fe_engine import compute

    inp = _retail()
    out = compute(inp)
    j = client.post("/compute", json=_req(inp)).json()

    assert j["headline"]["npv"] == format(out.npv, "f")
    assert j["headline"]["initial_capex"] == format(out.initial_capex, "f")
    assert j["inputs_hash"] == out.inputs_hash
    assert len(j["monthly"]) == out.horizon_months


def test_compute_respects_horizon(client):
    from fe_engine import compute

    inp = _print_shop().model_copy(update={"horizon_months": 24})
    j = client.post("/compute", json=_req(inp)).json()
    assert len(j["monthly"]) == 24
    assert j["horizon_months"] == 24
    assert j["headline"]["npv"] == format(compute(inp).npv, "f")


def test_compute_scenarios_ordered(client):
    j = client.post("/compute", json=_req(_cafe(), with_scenarios=True)).json()
    names = [s["name"] for s in j["scenarios"]]
    assert names == ["pessimistic", "base", "optimistic"]
    npvs = [float(s["npv"]) for s in j["scenarios"]]
    assert npvs[0] < npvs[1] < npvs[2]


def test_no_scenarios_unless_requested(client):
    j = client.post("/compute", json=_req(_retail())).json()
    assert j["scenarios"] == []
    assert j["monte_carlo"] is None
    assert j["sensitivity"] == []


# ── ADR-0003: لا احتمال نجاح عارياً ───────────────────────────────────


def test_monte_carlo_never_reads_as_probability(client):
    """أهم قيد منتجي: الرقم لا يُفصل عن تحفّظه، ولا يُسمّى «احتمالاً»."""
    j = client.post(
        "/compute", json=_req(_retail(), with_monte_carlo=True, monte_carlo_iterations=200)
    ).json()
    mc = j["monte_carlo"]
    assert mc is not None
    assert mc["share_of_scenarios_positive"] is not None
    assert "ليست احتمال نجاح" in mc["disclaimer_ar"]
    # الاسم القديم يجب ألّا يبقى — هو ما كان يُقرأ كاحتمال.
    assert "p_npv_positive" not in mc
    assert "p_cash_shortfall" not in mc
    # ولا حقل «احتمال نجاح» في أي مكان من الاستجابة.
    flat = str(j).lower()
    for term in ("success" + "_probability", "probability" + "_of_success"):
        assert term not in flat, f"مصطلح محظور ظهر في الاستجابة: {term}"


def test_monte_carlo_seed_is_reproducible(client):
    a = client.post(
        "/compute",
        json=_req(_retail(), with_monte_carlo=True, monte_carlo_iterations=200, monte_carlo_seed=9),
    ).json()["monte_carlo"]
    b = client.post(
        "/compute",
        json=_req(_retail(), with_monte_carlo=True, monte_carlo_iterations=200, monte_carlo_seed=9),
    ).json()["monte_carlo"]
    assert a == b


def test_monte_carlo_iteration_cap_rejected(client):
    """طلب ملايين تكرارات على محرّك 23 مللي = حجب خدمة. يُرفض قبل الحساب."""
    payload = _req(_retail(), with_monte_carlo=True)
    payload["monte_carlo_iterations"] = 10_000_000
    assert client.post("/compute", json=payload).status_code == 422


def test_monte_carlo_ranges_are_echoed(client):
    """المدى المطبَّق يُعاد للمستخدم — لا يبقى فرضاً خفياً."""
    j = client.post(
        "/compute",
        json=_req(
            _retail(),
            with_monte_carlo=True,
            monte_carlo_iterations=100,
            monte_carlo_price_range_pct="0.25",
        ),
    ).json()["monte_carlo"]
    assert j["price_range_pct"] == "0.25"


def test_activity_kind_changes_tax_regime(client):
    """نفس المدخلات، نشاط مختلف ⇒ ضريبة مختلفة. هذه وظيفة الجسر الأساسية."""
    goods = client.post(
        "/compute", json=_req(_retail(), activity_kind="goods_trade")
    ).json()
    services = client.post(
        "/compute", json=_req(_retail(), activity_kind="services")
    ).json()
    # 12% مقابل 5% على نفس رقم الأعمال ⇒ NPV مختلف جوهرياً.
    assert goods["headline"]["npv"] != services["headline"]["npv"]


def test_ifu_ineligible_activity_forces_real_regime(client):
    """BTPH مستثنى من IFU قانوناً ⇒ الحساب يستخدم IBS لا IFU."""
    p = _req(_retail(), activity_kind="btph")
    j = client.post("/compute", json=p).json()
    # أرضية IBS (833.33/شهر) لا أرضية IFU (2,500/شهر) — علامة النظام الحقيقي.
    first = j["monthly"][0]
    assert first["tax"] != "2500.00"


def test_exemption_months_reduce_tax(client):
    """إعفاء ANADE 36 شهراً ⇒ الضريبة = الأرضية فقط، لا المعدّل الكامل."""
    taxed = client.post("/compute", json=_req(_retail())).json()
    exempt = client.post(
        "/compute", json=_req(_retail(), tax_exemption_months=36)
    ).json()
    assert Decimal(exempt["monthly"][0]["tax"]) < Decimal(taxed["monthly"][0]["tax"])
    assert Decimal(exempt["monthly"][0]["tax"]) == Decimal("2500.00")


# ── التحذيرات القابلة للاستخدام ────────────────────────────────────────


def test_warnings_are_structured_and_coded(client):
    j = client.post("/compute", json=_req(_retail())).json()
    assert j["warnings"]
    for w in j["warnings"]:
        assert w["code"] and w["code"].isupper() or "_" in w["code"]
        assert w["severity"] in ("info", "caution", "critical")
        assert w["message_ar"]


def test_funding_gap_is_caution_with_field(client):
    from fe_engine.inputs import Financing

    inp = _retail().model_copy(
        update={"financing": _retail().financing.model_copy(update={"own_equity": __import__("decimal").Decimal("100000")})}
    )
    j = client.post("/compute", json=_req(inp)).json()
    gap = [w for w in j["warnings"] if w["code"] == "FUNDING_GAP"]
    assert gap, "نقص التمويل يجب أن يُصنَّف FUNDING_GAP"
    assert gap[0]["severity"] == "caution"
    assert gap[0]["field"] == "financing.own_equity"


def test_price_below_cost_is_critical(client):
    from decimal import Decimal

    inp = _retail()
    bad = inp.model_copy(
        update={"revenue": inp.revenue.model_copy(update={"price_per_unit": Decimal("40")})}
    )
    j = client.post("/compute", json=_req(bad)).json()
    crit = [w for w in j["warnings"] if w["severity"] == "critical"]
    assert any(w["code"] == "PRICE_AT_OR_BELOW_VARIABLE_COST" for w in crit)


# ── الرفض: العقود الصارمة ──────────────────────────────────────────────


def test_unknown_field_rejected(client):
    """حقل غير معروف = 422. تجاهله يعني أن المستخدم أرسل سعراً لم يُحسب."""
    payload = _req(_retail())
    payload["secret_extra"] = "x"
    assert client.post("/compute", json=payload).status_code == 422


def test_invalid_price_type_rejected(client):
    payload = _req(_retail())
    payload["inputs"]["revenue"]["price_per_unit"] = "not-a-number"
    assert client.post("/compute", json=payload).status_code == 422


def test_negative_units_rejected(client):
    payload = _req(_retail())
    payload["inputs"]["revenue"]["units_month_1"] = "-5"
    assert client.post("/compute", json=payload).status_code == 422


def test_missing_case_meta_rejected(client):
    inp = _retail()
    payload = {"inputs": inp.model_dump(mode="json")}
    assert client.post("/compute", json=payload).status_code == 422


def test_horizon_out_of_range_rejected(client):
    payload = _req(_retail())
    payload["inputs"]["horizon_months"] = 500
    assert client.post("/compute", json=payload).status_code == 422
