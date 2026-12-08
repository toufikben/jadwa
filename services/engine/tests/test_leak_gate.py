"""اختبارات بوابة عدم التسريب — البوابة نفسها تحتاج اختباراً.

بوابة تُنتج إيجابيات كاذبة يُتعلَّم تجاهلها، فتفقد قدرتها على الكشف حين
يكون التسريب حقيقياً. البوابة تُوازن بين اتجاهين:
  - إيجابي كاذب: «سعر سوق 2026» رُفض لأن 2026 رقم.
  - سلبي كاذب: «سعر الوحدة 120.00» مرّ لأن 120 أقل من 1000.
كلاهما خطأ. الاختبارات تثبّت الاتجاهين.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]  # feasibility-engine/
GATE_PATH = ROOT / "ops" / "ci" / "no_leak_gate.py"


def _load_gate():
    spec = importlib.util.spec_from_file_location("no_leak_gate", GATE_PATH)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def gate():
    return _load_gate()


SAFE_QUERIES = [
    "تجارة مواد البناء البليدة سعر سوق 2026",
    "مخبزة البليدة إيجار محل سعر سوق 2026",
    "خدمات طباعة الجزائر سعر سوق 2026",
    "مقهى وهران سعر سوق 2026",
    "أسعار الورق الطباعة الجزائر",              # بلا أرقام
    "معدّات مخبزة 3 أفران",                      # عدد، لا مبلغ
    "كم يستغرق استرداد رأس المال في المطاعم",    # بلا أرقام
    "معدل الضريبة IFU في الجزائر 2026",          # سنة فقط
]

LEAKY_QUERIES = [
    "مخبزة إيجار 45,000 دج",       # إيجار المستخدم بصيغة آلاف + عملة
    "رأس المال 1419000 دج",         # بلا فواصل، لكن العملة تُفصح
    "سعر الوحدة 120.00",            # منزلتان عشريتان = صيغة مبلغ
    "تكلفة العتاد 900000 دج",       # رأس مال + عملة
    "سعر 120 دج",                   # مبلغ صغير + عملة
]


@pytest.mark.parametrize("q", SAFE_QUERIES)
def test_safe_query_passes(gate, q):
    assert not gate._looks_like_money(q), f"إيجابي كاذب: {q}"


@pytest.mark.parametrize("q", LEAKY_QUERIES)
def test_leaky_query_detected(gate, q):
    assert gate._looks_like_money(q), f"تسريب لم يُكتشف: {q}"


def test_year_only_is_recognised(gate):
    assert gate._is_only_years("سوق 2026")


def test_mixed_year_and_money_is_not_year_only(gate):
    """سنة + رقم مالي = تسريب. لا يُغرّنا وجود السنة."""
    assert not gate._is_only_years("سعر 2026 كان 1,200,000")


def test_two_decimal_number_is_money_shape(gate):
    """120.00 صيغة مبلغ. تجاهلها كان ثقباً حقيقياً في البوابة."""
    assert gate._looks_like_money("سعر الوحدة 120.00")


def test_gate_passes_on_real_samples_file(gate):
    assert gate.main(str(ROOT / "ops" / "ci" / "leak_samples.json")) == 0


def test_gate_fails_on_injected_leak(gate, tmp_path):
    """حالة سلبية: لو دخل رقم مالي فعلاً، يجب أن تفشل البوابة."""
    payload = {"cases": [{"id": "injected", "query": "مخبزة إيجار 45,000 دج", "forbidden": []}]}
    f = tmp_path / "leak.json"
    f.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    assert gate.main(str(f)) == 1


def test_gate_allows_small_integer_without_currency(gate):
    """«3 أفران» ليس تسريباً — رقم عدّ بلا عملة."""
    assert not gate._looks_like_money("معدّات مخبزة 3 أفران")
