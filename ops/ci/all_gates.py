"""تشغيل كل بوابات CI محلياً — أمر واحد بدل خمسة.

الاستخدام:
    python ops/ci/all_gates.py

يُشغّل بالترتيب من الأرخص إلى الأغلى، ويتوقّف عند أول فشل، لأن الفشل الأول
غالباً هو السبب الجذري وما بعده ضجيج.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # feasibility-engine/
PY = sys.executable

GATES: list[tuple[str, list[str]]] = [
    # اختبار ذاتي أولاً: بوابة لا تُثبت أنها تحجب الفعل وتسمح بالنفي
    # قد تكون معطّلة بصمت — وهو ما حدث فعلاً.
    ("بوابة المصطلحات — اختبار ذاتي", [str(ROOT / "ops/ci/banned_terms.py"), "--self-test"]),
    ("مصطلحات محظورة (ADR-0003)", [str(ROOT / "ops/ci/banned_terms.py"), str(ROOT)]),
    ("عدم تسريب (ADR-0001)", [str(ROOT / "ops/ci/no_leak_gate.py")]),
    ("رخص التبعيات", [str(ROOT / "ops/ci/license_gate.py"), str(ROOT / "ops/ci/licenses.json")]),
    ("بيان الرخص مطابق للبيئة", [str(ROOT / "ops/ci/gen_licenses.py"), "--check"]),
    ("حالات ذهبية — مطابقة", [str(ROOT / "ops/ci/gen_golden.py"), "--check"]),
    ("أنواع TS مطابقة للعقد", [str(ROOT / "ops/ci/gen_types.py"), "--check"]),
    ("حتمية عبر عمليتين", [str(ROOT / "ops/ci/determinism_check.py")]),
    (
        "اختبارات المحرّك + بوابات العمارة",
        [str(ROOT / "ops/ci/run_pytest.py")],
    ),
    ("واجهة: أنواع + اختبارات", [str(ROOT / "ops/ci/ui_gate.py")]),
    # آخر البوابات: يُقلع خادماً حقيقياً ويُرسل HTTP. الأبطأ، وأقرب شيء
    # إلى ما يراه المستخدم — لا معنى لتشغيله إن سقط شيء قبله.
    ("الحلقة الكاملة عبر HTTP", [str(ROOT / "ops/ci/http_loop_check.py")]),
]


def main() -> int:
    for i, (name, args) in enumerate(GATES, 1):
        print(f"\n[{i}/{len(GATES)}] {name}")
        proc = subprocess.run([PY, *args], cwd=ROOT, check=False)
        if proc.returncode != 0:
            print(f"\n✗ توقّف عند: {name}")
            return proc.returncode
    print(f"\n{'=' * 50}\n✓ كل البوابات ({len(GATES)}) تمرّ")
    return 0


if __name__ == "__main__":
    sys.exit(main())
