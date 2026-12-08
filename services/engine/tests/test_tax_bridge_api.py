"""ربط الضرائب بالحزمة — من داخل API.

السؤال الحاكم: هل يستطيع عميل أن يُمرّر معدّلاً ضريبياً مزيفاً فيحصل على
حساب مختلف؟ الجواب يجب أن يكون «لا» افتراضياً.

سؤال ثانٍ: هل يستطيع عميل أن يُعلن نظاماً ضريبياً غير مؤهّل لنشاطه؟
الجواب أيضاً «لا» — النظام نتيجة قانونية لنوع النشاط، لا اختيار.
"""
from __future__ import annotations

import json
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
from conftest import _retail  # noqa: E402
from contracts.schemas import CaseMeta, ComputeRequest  # noqa: E402


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


def _payload(inputs=None, **kw) -> dict:
    req = ComputeRequest(
        case=CaseMeta(title="اختبار", sector="مخبز", wilaya="البليدة"),
        inputs=inputs if inputs is not None else _retail(),
        **kw,
    )
    return req.model_dump(mode="json")


# ── الحزمة تُستخدم فعلاً ───────────────────────────────────────────────


def test_response_declares_pack_version(client):
    j = client.post("/compute", json=_payload()).json()
    assert j["pack_version"], "الاستجابة يجب أن تُعلن إصدار الحزمة المستخدمة"
    assert j["pack_version"] == "2.0.0"


def test_pending_items_are_declared(client):
    j = client.post("/compute", json=_payload()).json()
    # البرامج الحكومية pending — تُعلَن للمستخدم، لا تُخفى.
    assert any(p.startswith("programs.") for p in j["pending_verifications"])


def test_tampered_tax_rate_does_not_change_result(client):
    """عميل يُرسل معدّلاً مزيفاً ⇒ النتيجة ثابتة. الحزمة هي المرجع."""
    honest = client.post("/compute", json=_payload()).json()

    tampered = _payload()
    tampered["inputs"]["tax"]["ibs_rate"] = "0.50"
    tampered["inputs"]["tax"]["ifu_rate"] = "0.99"
    fake = client.post("/compute", json=tampered).json()

    assert fake["headline"]["npv"] == honest["headline"]["npv"]
    assert fake["inputs_hash"] == honest["inputs_hash"]


def test_opt_out_uses_client_rates(client):
    """التجاوز الصريح يعمل — وهو مُوثَّق كتشخيص، لا كمسار إنتاج."""
    base = _payload(use_country_pack_tax=False)
    honest = client.post("/compute", json=_payload()).json()

    base["inputs"]["tax"]["ifu_rate"] = "0.10"
    overridden = client.post("/compute", json=base).json()

    assert overridden["headline"]["npv"] != honest["headline"]["npv"]


def test_activity_kind_drives_regime_not_client(client):
    """العميل لا يختار النظام؛ نوع نشاطه يحدّده."""
    p = _payload(activity_kind="btph")
    # محاولة إعلان IFU على نشاط مستثنى: الحزمة تفرض IBS.
    p["inputs"]["tax"]["regime"] = "ifu"
    j = client.post("/compute", json=p).json()
    assert j["pack_version"] == "2.0.0"
    # أرضية IBS 833.33 لا أرضية IFU 2,500.
    assert j["monthly"][0]["tax"] != "2500.00"


def test_unknown_activity_kind_rejected(client):
    r = client.post("/compute", json=_payload(activity_kind="no_such_activity"))
    assert r.status_code == 503
    assert "activity" in r.json()["detail"].lower() or "نشاط" in r.json()["detail"]


def test_vat_flag_reaches_the_engine(client):
    """`vat_registered` كان مثبَّتاً False دائماً في الجسر — عيب سابق.

    الآن يُمرَّر فعلاً: تسجيل TVA مع نظام حقيقي يخفض الإيراد الصافي 19%.
    """
    off = client.post(
        "/compute",
        json=_payload(_retail(), activity_kind="services", vat_registered=False),
    ).json()
    on = client.post(
        "/compute",
        json=_payload(_retail(), activity_kind="services", vat_registered=True),
    ).json()
    # خدمات = IFU ⇒ معفاة من TVA، فلا فرق. نجرّب نشاطاً حقيقياً.
    real_off = client.post(
        "/compute",
        json=_payload(_retail(), activity_kind="btph", vat_registered=False),
    ).json()
    real_on = client.post(
        "/compute",
        json=_payload(_retail(), activity_kind="btph", vat_registered=True),
    ).json()
    assert Decimal(real_on["monthly"][0]["revenue"]) < Decimal(
        real_off["monthly"][0]["revenue"]
    )
    assert off["monthly"][0]["revenue"] == on["monthly"][0]["revenue"]


def test_amounts_are_ttc_vs_ht_changes_revenue(client):
    """TTC مقابل HT ليس تفصيلاً — فرق 19% في الإيراد كل شهر."""
    ttc = client.post(
        "/compute",
        json=_payload(_retail(), activity_kind="btph", vat_registered=True,
                      amounts_are="TTC"),
    ).json()
    ht = client.post(
        "/compute",
        json=_payload(_retail(), activity_kind="btph", vat_registered=True,
                      amounts_are="HT"),
    ).json()
    assert Decimal(ttc["monthly"][0]["revenue"]) < Decimal(ht["monthly"][0]["revenue"])
    ratio = Decimal(ht["monthly"][0]["revenue"]) / Decimal(ttc["monthly"][0]["revenue"])
    assert abs(ratio - Decimal("1.19")) < Decimal("0.01")


# ── سلوك التدهور ───────────────────────────────────────────────────────


def test_missing_pack_fails_loudly(client, monkeypatch):
    """غياب الحزمة = 503 صريح، لا سقوط صامت إلى الافتراضيات."""
    import app as app_module

    def boom():
        raise RuntimeError("حزمة مفقودة للاختبار")

    monkeypatch.setattr(app_module, "_load_dz_pack", boom)
    r = client.post("/compute", json=_payload())
    assert r.status_code == 503
    assert "الحزمة" in r.json()["detail"]


def test_missing_pack_still_reports_pending_on_opt_out(client, monkeypatch):
    """مع تجاوز الحزمة، الحساب يعمل لكن التحفّظ يُعلَن."""
    import app as app_module

    def boom():
        raise RuntimeError("لا حزمة")

    monkeypatch.setattr(app_module, "_load_dz_pack", boom)
    r = client.post("/compute", json=_payload(use_country_pack_tax=False))
    assert r.status_code == 200
    assert r.json()["pending_verifications"]


# ── الحساب نفسه لم يتغيّر ──────────────────────────────────────────────


def test_golden_number_stable_through_pack_bridge(client):
    """الرقم الذهبي لا يتغيّر بسبب مرور الضرائب عبر الجسر."""
    g = json.loads(
        (ROOT / "data/golden/case_bakery_blida.dz.json").read_text(encoding="utf-8")
    )
    payload = {
        "case": {"title": "مخبزة", "sector": "مخبز", "wilaya": "البليدة"},
        "inputs": g["inputs"],
    }
    j = client.post("/compute", json=payload).json()
    assert j["headline"]["npv"] == g["expected"]["npv"]
    assert j["inputs_hash"] == g["expected"]["inputs_hash"]
