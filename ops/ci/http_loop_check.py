"""فحص الحلقة الكاملة عبر HTTP حقيقي — لا `TestClient`.

لماذا هذا الملف موجود:
    `TestClient` يختبر التطبيق بلا شبكة. يمرّ حتى لو كان `serve.py` لا يعمل،
    أو CORS مكسور، أو التسلسل يفشل على السلك. هذا الفحص يُقلع uvicorn فعلياً
    على مقبس TCP، يُرسل JSON عبر `urllib`، ويقارن `npv` بالحالة الذهبية.

لماذا خيط لا `subprocess`:
    تشغيل `serve.py` كعملية فرعية فشل مراراً بالبدء داخل سكربت بايثون على
    هذا الجهاز (بلا رسالة خطأ مفيدة — المخرجات تُبتلع). uvicorn يمنح
    `Server.serve()` يمكن إيقافه بإشارة `should_exit` من الخيط الرئيسي،
    فيبقى نفس المسار البرمجي الذي يستخدمه `serve.py` بلا هشاشة العملية.
"""
from __future__ import annotations

import json
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

for rel in ("services/engine", "packages", "services/api"):
    p = str(ROOT / rel)
    if p not in sys.path:
        sys.path.insert(0, p)


def _free_port() -> int:
    """مقبس مغلق يختار المنفذ ثم يُغلقه — فجوة صغيرة لكن كافية لفحص محلي."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait_ready(base: str, timeout_s: float = 30.0) -> dict:
    deadline = time.monotonic() + timeout_s
    last: Exception | None = None
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"{base}/health", timeout=2) as r:
                return json.loads(r.read().decode("utf-8"))
        except (urllib.error.URLError, OSError, ConnectionError) as exc:
            last = exc
            time.sleep(0.2)
    raise RuntimeError(f"الخادم لم يستجب خلال {timeout_s}s: {last}")


def main() -> int:
    import uvicorn

    from app import app

    port = _free_port()
    base = f"http://127.0.0.1:{port}"

    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    failures: list[str] = []
    try:
        health = _wait_ready(base)
        print(f"health      : {health['status']} | packs={health['packs']} | engine={health['engine_version']}")
        if health["status"] != "ok":
            failures.append(f"/health ليست ok: {health}")

        with urllib.request.urlopen(f"{base}/packs/dz", timeout=10) as r:
            pack = json.loads(r.read().decode("utf-8"))
        print(f"pack        : {pack['code']} {pack['pack_version']} | pending={len(pack['pending_verifications'])}")
        if not pack["tax_rates"]:
            failures.append("/packs/dz بلا معدّلات ضريبية")

        golden_path = ROOT / "data/golden/case_bakery_blida.dz.json"
        golden = json.loads(golden_path.read_text(encoding="utf-8"))
        payload = {
            "case": {"title": "مخبزة البليدة", "sector": "مخبز", "wilaya": "البليدة"},
            "inputs": golden["inputs"],
            "with_scenarios": True,
            "with_sensitivity": True,
        }
        req = urllib.request.Request(
            f"{base}/compute",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"content-type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=120) as r:
            computed = json.loads(r.read().decode("utf-8"))

        npv = computed["headline"]["npv"]
        expected = golden["expected"]["npv"]
        print(f"HTTP npv    : {npv}")
        print(f"golden npv  : {expected}")
        print(f"match       : {npv == expected}")
        if npv != expected:
            failures.append(f"NPV عبر HTTP {npv} ≠ الذهبي {expected}")

        rows = computed["monthly"]
        if len(rows) != 60:
            failures.append(f"عدد الصفوف الشهرية {len(rows)} ≠ 60")
        if "is_cash_negative" not in rows[0]:
            failures.append("الصف الشهري بلا is_cash_negative — العقد غير مطبَّق")
        # كل مبلغ يجب أن يصل نصاً — رقم JSON يعني تحويلاً إلى float في مكان ما.
        # `bool` نوع فرعي من `int` في بايثون: نستثنيه صراحةً وإلا عُدّ
        # is_cash_negative تسريباً مالياً.
        numeric = [
            k
            for k, v in rows[0].items()
            if isinstance(v, (int, float)) and not isinstance(v, bool) and k != "month"
        ]
        if numeric:
            failures.append(f"حقول مالية وصلت أرقاماً لا نصوصاً: {numeric}")

        if not isinstance(rows[0]["is_cash_negative"], bool):
            failures.append("is_cash_negative ليس منطقياً — العقد مكسور")

        irr = computed["headline"]["irr"]
        print(f"irr         : {irr}")
        print(f"scenarios   : {[(s['name'], s['npv']) for s in computed['scenarios']]}")
        print(f"sensitivity : {len(computed['sensitivity'])} متغيّراً")

        # CORS: الأصل المحلي يجب أن يُقبل — الواجهة تُخدم من 5173 في التطوير.
        preq = urllib.request.Request(
            f"{base}/compute",
            method="OPTIONS",
            headers={
                "origin": "http://localhost:5173",
                "access-control-request-method": "POST",
                "access-control-request-headers": "content-type",
            },
        )
        try:
            with urllib.request.urlopen(preq, timeout=10) as r:
                allow = r.headers.get("access-control-allow-origin")
        except urllib.error.HTTPError as exc:
            allow = exc.headers.get("access-control-allow-origin") if exc.headers else None
        print(f"cors        : {allow}")
        if allow != "http://localhost:5173":
            failures.append(f"CORS لا يسمح لأصل الواجهة: {allow}")

        # طلب غير صالح يجب أن يُرفض بـ 422 لا أن يُحسب بصمت.
        bad = urllib.request.Request(
            f"{base}/compute",
            data=json.dumps({"inputs": {}}).encode(),
            headers={"content-type": "application/json"},
        )
        try:
            with urllib.request.urlopen(bad, timeout=20) as r:
                failures.append(f"طلب ناقص قُبل بالرمز {r.status} بدل الرفض")
        except urllib.error.HTTPError as exc:
            print(f"bad request : {exc.code} (متوقّع 422)")
            if exc.code != 422:
                failures.append(f"طلب ناقص أُعيد بـ {exc.code} بدل 422")

        # ── الاستخلاص من نصّ حرّ عبر HTTP ──────────────────────────────
        # العقد الحرج: كل قيمة تحمل اقتباساً موجوداً حرفياً في نصّ المستخدم.
        # لو انكسر هذا، صار المساعد يُنشئ أرقاماً تدخل محرّكاً مالياً.
        intake_text = (
            "نفتح مخبزة في البليدة. الإيجار 45 ألف شهرياً، الرواتب 120 ألف، "
            "الفرن والعتاد 900 ألف، ونبيع الخبزة بـ 10 دج وتكلفتنا 3 دج. "
            "نبيع 10 آلاف خبزة في الشهر."
        )
        ireq = urllib.request.Request(
            f"{base}/intake",
            data=json.dumps({"text": intake_text}, ensure_ascii=False).encode("utf-8"),
            headers={"content-type": "application/json"},
        )
        with urllib.request.urlopen(ireq, timeout=30) as r:
            intake = json.loads(r.read().decode("utf-8"))

        print(f"intake      : {len(intake['values'])} قيمة | "
              f"مغطّى={len(intake['covered_fields'])} غائب={len(intake['missing_fields'])}")
        for v in intake["values"]:
            quote = v["quote"]
            if not quote or quote not in intake_text:
                failures.append(f"اقتباس غير موجود في نصّ المستخدم: {quote!r}")
            elif intake_text[v["start"]:v["end"]] != quote:
                failures.append(f"موضع الاقتباس خاطئ لـ {quote!r}")
        if intake["missing_fields"]:
            failures.append(f"حقول مطلوبة غابت: {intake['missing_fields']}")

        # نصّ بلا أرقام: لا قيم مُختلقة، ولا أخطاء.
        ireq2 = urllib.request.Request(
            f"{base}/intake",
            data=json.dumps({"text": "أريد فتح مشروع صغير"}, ensure_ascii=False).encode("utf-8"),
            headers={"content-type": "application/json"},
        )
        with urllib.request.urlopen(ireq2, timeout=30) as r:
            empty = json.loads(r.read().decode("utf-8"))
        if empty["values"]:
            failures.append(f"نصّ بلا أرقام أنتج قيماً: {empty['values']}")

    finally:
        server.should_exit = True
        thread.join(timeout=15)

    print("=" * 50)
    if failures:
        for f in failures:
            print(f"✗ {f}")
        return 1
    print("✓ الحلقة الكاملة عبر HTTP مطابقة للحالة الذهبية")
    return 0


if __name__ == "__main__":
    sys.exit(main())
