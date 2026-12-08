"""اختبارات بوابة الترخيص — البوابة نفسها تحتاج اختباراً.

لماذا هذه الاختبارات ضرورية:
    الخلل الأصلي كان صامتاً تماماً. البوابة كانت تقارن النصّ الكامل بالمجموعة،
    فحزمة `"BSD-3-Clause AND AGPL-3.0"` **تمرّ**. لا خطأ، لا تحذير، لا أثر في
    السجلّ — إلى أن يأتي تدقيق قانوني قبل الإطلاق.

    الاختبارات تثبّت دلالة التعبير لا صياغته:
      AND ← كلتاهما تُشحن ← أي جهة مانعة تكفي.
      OR  ← يمكن اختيار إحداهما ← كلتاهما يجب أن تكون مانعة.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
GATE_PATH = ROOT / "ops" / "ci" / "license_gate.py"


def _load_gate():
    spec = importlib.util.spec_from_file_location("license_gate", GATE_PATH)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def gate():
    return _load_gate()


PERMISSIVE = [
    "MIT",
    "BSD-3-Clause",
    "Apache-2.0",
    "MIT OR Apache-2.0",
    "BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0",  # numpy
    "MPL-2.0",
    "The Unlicense",
    "PSF-2.0",
    "BSD-3-Clause AND Apache-2.0",
    "Apache-2.0 OR MIT",
    "",
    # `OR` يمنح مخرجاً: يمكن شحن الطرف المتساهل وحده.
    "Apache-2.0 WITH LLVM-exception OR AGPL-3.0",
    "MIT OR AGPL-3.0-only AND BSD-3-Clause",  # = MIT OR (AGPL AND BSD)
    "AGPL-3.0 OR MIT",
]

BLOCKING_CASES = [
    "AGPL-3.0",
    "AGPL-3.0-only",
    "AGPL-3.0-or-later",
    "agpl-3.0",            # اختلاف الحالة لا يجب أن يُخفي الرخصة
    "AGPL-3.0-ONLY",
    "CC-BY-NC-4.0",
    "SSPL-1.0",
    # الحالات التي كانت تمرّ صامتة — جوهر الإصلاح:
    "BSD-3-Clause AND AGPL-3.0",
    "(MIT AND AGPL-3.0-or-later)",
    "CC0-1.0 AND CC-BY-NC-SA-4.0",
    # AND أقوى من OR: (AGPL AND BSD) مانعة، وحينها OR لا يُنجي.
    "SSPL-1.0 OR AGPL-3.0",
]


@pytest.mark.parametrize("expr", PERMISSIVE)
def test_permissive_passes(gate, expr):
    assert not gate.is_blocking(expr), f"إيجابي كاذب: {expr}"


@pytest.mark.parametrize("expr", BLOCKING_CASES)
def test_blocking_detected(gate, expr):
    assert gate.is_blocking(expr), f"رخصة مانعة لم تُكتشف: {expr}"


def test_or_of_two_blocking_is_blocking(gate):
    """OR يعني «اختر واحدة» — إن كانتا مانعتين فلا مخرج."""
    assert gate.is_blocking("AGPL-3.0 OR SSPL-1.0")


def test_or_with_permissive_alternative_is_fine(gate):
    """OR يعني خياراً: يمكن اختيار الطرف المتساهل."""
    assert not gate.is_blocking("AGPL-3.0 OR MIT")


def test_and_requires_all_but_any_blocking_poisons(gate):
    assert gate.is_blocking("MIT AND AGPL-3.0")
    assert not gate.is_blocking("MIT AND Apache-2.0")


def test_with_exception_keeps_identity(gate):
    """`WITH <exception>` يعدّل التطبيق لا هوية الرخصة."""
    assert gate.is_blocking("AGPL-3.0 WITH Classpath-exception-2.0")
    assert not gate.is_blocking("GPL-2.0 WITH Classpath-exception-2.0")


def test_documented_exception_is_honoured(gate, tmp_path):
    payload = {
        "packages": [
            {"name": "surya-ocr", "version": "0.14.0", "license": "GPL-3.0", "dev_only": False},
            {"name": "pyinstaller", "version": "6.0", "license": "GPL-2.0", "dev_only": False},
        ]
    }
    f = tmp_path / "lic.json"
    f.write_text(json.dumps(payload), encoding="utf-8")
    assert gate.main(str(f)) == 0


def test_gate_fails_on_real_manifest_with_injected_blocking(gate, tmp_path):
    """حالة سلبية كاملة عبر `main`، لا الدالة وحدها."""
    payload = {
        "packages": [
            {"name": "numpy", "version": "2.5.5", "license": "BSD-3-Clause", "dev_only": False},
            {"name": "some-agpl-lib", "version": "1.0", "license": "MIT AND AGPL-3.0", "dev_only": False},
        ]
    }
    f = tmp_path / "lic.json"
    f.write_text(json.dumps(payload), encoding="utf-8")
    assert gate.main(str(f)) == 1


def test_real_manifest_passes(gate):
    """البيئة المثبَّتة فعلاً — الهدف النهائي للبوابة."""
    manifest = ROOT / "ops" / "ci" / "licenses.json"
    if not manifest.exists():
        pytest.skip("licenses.json غير مولَّد — شغّل gen_licenses.py")
    assert gate.main(str(manifest)) == 0
