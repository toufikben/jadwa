"""تنقية استعلامات الويب — ADR-0001.

الدالة الوحيدة المسموح لها بناء نصّ يخرج إلى الإنترنت.
لا مدخل مالي، لا اسم ملف، لا معرّف مشروع.
"""
from __future__ import annotations

import re
from typing import Iterable

# كلمات عامة مسموحة في الاستعلام (نشاط + مكان + زمن + نوع بيانات)
_ALLOWED_SHAPE = re.compile(r"^[\u0600-\u06FF\w\s]{3,120}$")
_STRIP = re.compile(r"[\"'`<>\\]")


def canonical_sector(sector: str) -> str:
    """يُعيد تسمية عامة للقطاع — لا تُمرَّر التسمية الحرة للمستخدم كما هي."""
    s = _STRIP.sub("", (sector or "").strip())
    s = re.sub(r"\s+", " ", s)
    return s[:60] if _ALLOWED_SHAPE.match(s) else "نشاط تجاري"


def sanitize_query_for_web(idea: str, sector: str, wilaya: str, year: int = 2026) -> str:
    """يبني استعلاماً عاماً. **لا يستخدم `idea` إطلاقاً** — وهذا مقصود.

    المعامل `idea` موجود في التوقيع فقط ليُقرأ في المراجعة أنه لا يُستخدم.
    """
    del idea  # لا يُستخدم بالتصميم — مدخل حرّ قد يحوي أرقاماً وأسماء
    sector_clean = canonical_sector(sector)
    wilaya_clean = canonical_sector(wilaya)
    return f"{sector_clean} {wilaya_clean} سعر سوق {year}"


def sanitize_url_template(template: str) -> str:
    """يمنع قوالب روابط تحمل مساراً محلياً أو صلاحيات مضمّنة."""
    if re.search(r"[A-Za-z]:\\\\|file://|/home/", template):
        raise ValueError("رابط غير صالح: مسار محلي")
    if "@" in template.split("//")[-1].split("/")[0]:
        raise ValueError("رابط يحمل بيانات دخول مضمّنة")
    return template.strip()


def assert_no_leak(text: str, forbidden: Iterable[str]) -> None:
    """فحص دفاعي — يُستخدم في الاختبارات وقبل أي طلب خارجي."""
    for token in forbidden:
        if token and str(token) in text:
            raise AssertionError(f"تسريب '{token}' في: {text}")
    if re.search(r"\b\d{4,}\b", text):
        raise AssertionError(f"رقم مالي محتمل في استعلام خارجي: {text}")
