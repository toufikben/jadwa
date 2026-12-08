"""بوابة الواجهة — الأنواع والاختبارات.

لماذا بوابة منفصلة: `gen_types.py` يتحقّق أن الأنواع **مطابقة للعقد**، لكنه
لا يعرف هل TypeScript يقبلها. ملف نوع صالح نصّياً قد يفشل الترجمة. هذه البوابة
تُشغّل `tsc` فعلياً.

تُتخطّى بهدوء إن لم يكن `node_modules` موجوداً — البوابة التي تُفشل البناء لأن
المطوّر لم يُثبّت npm تُعلَّم تجاهلاً، فتفقد قيمتها.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # feasibility-engine/
UI = ROOT / "apps" / "ui"


def _run(cmd: list[str], label: str) -> int:
    print(f"  · {label}")
    proc = subprocess.run(cmd, cwd=UI, check=False, shell=(sys.platform == "win32"))
    return proc.returncode


def main() -> int:
    if shutil.which("npm") is None:
        print("⚠ npm غير متاح — تخطّي بوابة الواجهة")
        return 0

    if not (UI / "node_modules").exists():
        print("⚠ node_modules غائب — شغّل `npm install` في apps/ui. تخطّي.")
        return 0

    if _run(["npm", "run", "typecheck"], "typecheck (tsc --noEmit)") != 0:
        print("✗ فشل تحقّق الأنواع")
        return 1

    if _run(["npm", "test"], "اختبارات التنسيق") != 0:
        print("✗ فشلت اختبارات التنسيق")
        return 1

    print("✓ الواجهة: الأنواع والاختبارات تمرّ")
    return 0


if __name__ == "__main__":
    sys.exit(main())
