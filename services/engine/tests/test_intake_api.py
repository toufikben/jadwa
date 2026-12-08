"""نقطة `/intake` — الحارس عند حدود الشبكة.

الاستخلاص له اختباراته. هنا نتحقّق من العقد: ماذا يُعاد عبر JSON، وماذا
يُرفض، وأن الخدمة **لا تُكمِل** رقماً غائباً.
"""
from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[3]  # feasibility-engine/
for p in (ROOT / "services/engine", ROOT / "packages", ROOT / "services/api"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from app import INTAKE_REQUIRED_FIELDS, app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


TEXT = (
    "نفتح مخبزة في البليدة. الإيجار 45 ألف شهرياً، الرواتب 120 ألف، "
    "الفرن والعتاد 900 ألف، ونبيع الخبزة بـ 10 دج وتكلفتنا 3 دج. "
    "نبيع 10 آلاف خبزة في الشهر."
)


def test_intake_returns_verified_values(client):
    r = client.post("/intake", json={"text": TEXT})
    assert r.status_code == 200
    d = r.json()
    f = {v["field"]: Decimal(v["value"]) for v in d["values"] if v["field"]}
    assert f["rent_month"] == Decimal(45000)
    assert f["salaries_month"] == Decimal(120000)
    assert f["capex"] == Decimal(900000)
    assert f["price_per_unit"] == Decimal(10)
    assert f["unit_cost"] == Decimal(3)
    assert f["units_month"] == Decimal(10000)


def test_every_value_carries_a_quote_present_in_text(client):
    """العقد الجوهري: لا قيمة تُعاد بلا اقتباس حرفي من نصّ المستخدم."""
    d = client.post("/intake", json={"text": TEXT}).json()
    for v in d["values"]:
        assert v["quote"], f"قيمة بلا اقتباس: {v}"
        assert v["quote"] in TEXT, f"اقتباس غير موجود في النصّ: {v['quote']!r}"
        assert TEXT[v["start"]:v["end"]] == v["quote"]


def test_all_required_fields_covered_means_no_missing(client):
    d = client.post("/intake", json={"text": TEXT}).json()
    assert d["missing_fields"] == []
    assert set(INTAKE_REQUIRED_FIELDS) <= set(d["covered_fields"])


def test_missing_fields_are_declared_not_invented(client):
    """إيجار فقط ← بقية الحقول تُعلَن غائبة، ولا تُخمَّن قيمتها."""
    d = client.post("/intake", json={"text": "الإيجار 45 ألف"}).json()
    assert "capex" in d["missing_fields"]
    assert "price_per_unit" in d["missing_fields"]
    # ولا قيمة مُختلقة لأي حقل غير مذكور.
    covered = {v["field"] for v in d["values"] if v["field"]}
    assert "capex" not in covered


def test_no_numbers_returns_empty_not_defaults(client):
    d = client.post("/intake", json={"text": "أريد فتح مشروع صغير"}).json()
    assert d["values"] == []
    assert "لم يُعثر" in d["note_ar"]


def test_blank_text_rejected(client):
    assert client.post("/intake", json={"text": ""}).status_code == 422
    assert client.post("/intake", json={"text": "   "}).status_code == 422


def test_extra_field_rejected(client):
    """`extra="forbid"`: حقل تلميح خفيّ مرفوض — لا يمكن تمرير رقم خارج النصّ."""
    r = client.post("/intake", json={"text": "الإيجار 45 ألف", "hints": {"capex": 1}})
    assert r.status_code == 422


def test_plausibility_flag_present(client):
    d = client.post("/intake", json={"text": TEXT}).json()
    for v in d["values"]:
        assert isinstance(v["is_plausible"], bool)
        assert v["is_plausible"] is True


def test_arabic_separator_amounts_flow_through_json(client):
    """`1٬419٬000` يجب أن تصل 1419000 لا 1."""
    d = client.post("/intake", json={"text": "رأس المال 1٬419٬000 دج"}).json()
    assert Decimal(d["values"][0]["value"]) == Decimal(1419000)


def test_intake_does_not_compute(client):
    """`/intake` لا يُعيد NPV. الفصل: استخلاص ← تأكيد ← حساب."""
    d = client.post("/intake", json={"text": TEXT}).json()
    assert "headline" not in d
    assert "npv" not in d


def test_conflicting_values_are_declared_not_silently_resolved(client):
    """«سعر القهوة 80 دج وسعر العصير 120 دج» ← تعارض مُعلَن.

    الواجهة التي تأخذ الأخير تُغيّر النتيجة بلا أن يقول المستخدم شيئاً.
    الصمت هنا رقم خاطئ يدخل محرّكاً حتمياً.
    """
    text = "سعر القهوة 80 دج، سعر العصير 120 دج."
    d = client.post("/intake", json={"text": text}).json()
    assert len(d["conflicts"]) == 1
    c = d["conflicts"][0]
    assert c["field"] == "price_per_unit"
    assert sorted(Decimal(v) for v in c["values"]) == [Decimal(80), Decimal(120)]
    assert len(c["quotes"]) == 2
    # النصّ يقول ذلك صراحةً، لا يُخفيه.
    assert "أكثر من رقم" in d["note_ar"]


def test_no_conflict_when_same_field_repeats_same_value(client):
    """تكرار نفس الرقم ليس تعارضاً — لا نُزعج المستخدم بلا سبب."""
    d = client.post("/intake", json={"text": "الإيجار 45 ألف. الإيجار 45 ألف."}).json()
    assert d["conflicts"] == []


def test_conflicts_empty_list_by_default(client):
    d = client.post("/intake", json={"text": TEXT}).json()
    assert d["conflicts"] == []

