"""توليد بيان الرخص من البيئة المثبَّتة فعلاً.

لماذا لا يُكتب `licenses.json` يدوياً:
    بيان يدوي يتعفّن عند أول `pip install`. البوابة تُصبح مسرحاً: تفحص قائمة
    لا علاقة لها بما يُشحن. القراءة من `importlib.metadata` تجعل البوابة تقيس
    الحقيقة، وتكشف التبعية الانتقالية التي أدخلت AGPL بلا أن يلاحظها أحد.

الاستخدام:
    python ops/ci/gen_licenses.py           # يكتب licenses.json
    python ops/ci/gen_licenses.py --check   # يفشل إن اختلف عن الواقع
"""
from __future__ import annotations

import json
import sys
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "ops/ci/licenses.json"

# ما لا يُشحن مع المنتج: أدوات تطوير فقط. تُذكر صراحةً، لا تُخفى.
DEV_ONLY = {"pytest", "ruff", "mypy", "hypothesis", "coverage", "pip", "setuptools", "wheel"}


def _license_of(dist: metadata.Distribution) -> str:
    """اسم الرخصة من المصدر الرسمي.

    `License-Expression` (PEP 639) أدقّ من `License` الحرّ، ويأتي منه
    `Classifier` أحياناً. الترتيب: تعبير ← تصنيف ← حقل حرّ.
    """
    meta = dist.metadata
    expr = meta.get("License-Expression")
    if expr:
        return expr.strip()

    for clf in meta.get_all("Classifier") or []:
        if clf.startswith("License ::"):
            tail = clf.split("::")[-1].strip()
            # "OSI Approved :: MIT License" ← "MIT License"
            for prefix in ("OSI Approved :: ", "Other/Proprietary License", "Public Domain"):
                if tail.startswith(prefix):
                    tail = tail[len(prefix):]
            if tail:
                return tail.split(" License")[0] if tail.endswith(" License") else tail

    raw = (meta.get("License") or "").strip()
    if raw and "\n" not in raw and len(raw) < 60:
        return raw
    return ""


def collect() -> list[dict]:
    pkgs: list[dict] = []
    seen: set[str] = set()
    for dist in metadata.distributions():
        name = (dist.metadata.get("Name") or "").strip()
        if not name:
            continue
        key = name.lower().replace("_", "-")
        if key in seen:
            continue
        seen.add(key)
        pkgs.append(
            {
                "name": name,
                "version": dist.version,
                "license": _license_of(dist),
                "dev_only": key in DEV_ONLY,
            }
        )
    pkgs.sort(key=lambda p: p["name"].lower())
    return pkgs


def render(pkgs: list[dict]) -> str:
    return json.dumps(
        {
            "_comment": "مولَّد بـ ops/ci/gen_licenses.py — لا يُحرَّر يدوياً.",
            "packages": pkgs,
        },
        ensure_ascii=False,
        indent=1,
    ) + "\n"


def main(argv: list[str]) -> int:
    check = "--check" in argv
    pkgs = collect()
    text = render(pkgs)

    if check:
        if not OUT.exists():
            print("✗ licenses.json غائب — شغّل gen_licenses.py")
            return 1
        if OUT.read_text(encoding="utf-8") != text:
            print("✗ licenses.json لا يطابق البيئة المثبَّتة — أعد التوليد")
            return 1
        print(f"✓ بيان الرخص مطابق ({len(pkgs)} حزمة)")
        return 0

    OUT.write_text(text, encoding="utf-8")
    unknown = [p["name"] for p in pkgs if not p["license"] and not p["dev_only"]]
    print(f"✓ كُتب {OUT.name} ({len(pkgs)} حزمة)")
    if unknown:
        print(f"  ⚠ {len(unknown)} حزمة برخصة غير معلنة: {', '.join(unknown[:6])}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
