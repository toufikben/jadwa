"""تشغيل خدمة API محلياً — أمر واحد.

لماذا ملف بدل `uvicorn app:app`: الخدمة تحتاج `services/engine` و`packages`
على مسار الاستيراد. تشغيل uvicorn من `services/api` مباشرة يفقد هذين المسارين
ويسقط بـ `ModuleNotFoundError: fe_engine`. هنا نضبط المسارات ثم نُشغّل.

الاستخدام:
    python services/api/serve.py            # 127.0.0.1:8000
    python services/api/serve.py --port 8010
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # feasibility-engine/

for rel in ("services/engine", "packages", "services/api"):
    path = str(ROOT / rel)
    if path not in sys.path:
        sys.path.insert(0, path)


def main() -> int:
    parser = argparse.ArgumentParser(description="تشغيل خدمة الجدوى المحلية")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--reload", action="store_true")
    args = parser.parse_args()

    import uvicorn  # noqa: PLC0415 — بعد ضبط المسارات

    uvicorn.run(
        "app:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
        reload_dirs=[str(ROOT / "services/api"), str(ROOT / "services/engine")] if args.reload else None,
        log_level="info",
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
