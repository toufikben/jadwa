"""بوابة الحتمية عبر العمليات — الرقم يجب أن يكون متطابقاً بايت ببايت.

لماذا عملية منفصلة: كثير من مصادر عدم الحتمية لا تظهر داخل عملية واحدة:
  - PYTHONHASHSEED يؤثّر على ترتيب dict/set في عمليات مختلفة.
  - ترتيب المفاتيح في JSON قد يختلف.
  - الوقت/المنطقة الزمنية قد تتسرّب إلى التنسيق.

هذه البوابة تُشغّل نفس الحساب في عمليتين مستقلّتين وتقارن النصّ الكامل.
إن اختلفا، فالمحرّك ليس حتمياً — وكل رقم يُعرض للمستخدم يصبح غير قابل للتدقيق.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENGINE = ROOT / "services" / "engine"

_PROBE = r"""
import json, sys
sys.path.insert(0, r"{engine}")
sys.path.insert(0, r"{tests}")
from conftest import _retail, _cafe, _print_shop
from fe_engine import compute
from fe_engine.montecarlo import run_monte_carlo

out = {{}}
for name, fn in (("bakery", _retail), ("cafe", _cafe), ("print", _print_shop)):
    inp = fn()
    o = compute(inp, with_scenarios=True)
    mc = run_monte_carlo(inp, iterations=500, seed=7)
    out[name] = {{
        "json": o.model_dump_json(),
        "mc": mc.model_dump_json(),
    }}
print(json.dumps(out, sort_keys=True))
"""


def _run(env_extra: dict[str, str]) -> str:
    code = _PROBE.format(engine=ENGINE, tests=ENGINE / "tests")
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env.update(env_extra)
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(f"المحرّك فشل في عملية فرعية:\n{proc.stderr}")
    return proc.stdout


def main() -> int:
    # بذرتا hash مختلفتان + منطقة زمنية مختلفة: أقسى شرط عملي.
    a = _run({"PYTHONHASHSEED": "0", "TZ": "UTC"})
    b = _run({"PYTHONHASHSEED": "12345", "TZ": "Africa/Algiers"})

    if a != b:
        try:
            ja, jb = json.loads(a), json.loads(b)
        except json.JSONDecodeError:
            print("✗ المخرجات ليست JSON صالحاً")
            return 1
        for case in ja:
            if ja[case] != jb.get(case):
                print(f"✗ عدم حتمية في الحالة: {case}")
                for key in ja[case]:
                    if ja[case][key] != jb[case].get(key):
                        print(f"    يختلف في: {key}")
        return 1

    print("✓ المحرّك حتمي عبر عمليتين بذرتَي hash ومنطقتين زمنيتين")
    return 0


if __name__ == "__main__":
    sys.exit(main())
