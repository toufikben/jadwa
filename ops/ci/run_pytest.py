"""تشغيل pytest على محرّك الجدوى — من جذر المستودع.

لماذا ملف وسيط: `pytest` يحتاج `cwd` داخل `services/engine` ليجد `pytest.ini`
و`pythonpath`. تشغيله من الجذر مباشرة يفقد الإعداد ويُخفق باستيرادات وهمية.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # feasibility-engine/
ENGINE = ROOT / "services" / "engine"


def main() -> int:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--no-header"],
        cwd=ENGINE,
        check=False,
    )
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
