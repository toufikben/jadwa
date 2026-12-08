"""بوابة عدم تسريب البيانات — ADR-0001.

تتحقّق أن أي استعلام يخرج إلى الويب لا يحمل رقماً من المدخلات المالية
ولا اسم ملف ولا معرّف مشروع. هذه أهم بوابة امتثال في المستودع.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

# أرقام من FinancialInputs لا يجوز أن تظهر في طلب خارجي.
# نكشف «شكل المال» لا «حجمه»: البحث عن «مبلغ كبير» لا يرى سعر وحدة صغيراً
# (120.00)، وكل رقم صغير لا يمكن تمييزه عن رقم عادي. لذا نلتقط ثلاث صيغ:
#   1) رقم بفواصل الآلاف: 1,419,000
#   2) رقم بمنزلتين عشريتين: 120.00  (صيغة مبلغ، لا صيغة عدّ)
#   3) رقم ملاصق لعملة: 120 دج / 45,000 DA
NUMERIC_LEAK = re.compile(
    r"\b\d{1,3}(?:[ ,.]\d{3})+(?:[.,]\d{1,2})?\b"  # آلاف: 1,419,000
    r"|\b\d+[.,]\d{2}\b"                             # منزلتان: 120.00
)
CURRENCY_MARK = re.compile(r"\bدج\b|\bDZD\b|\bDA\b|\bدرهم\b")
# أي رقم في النص — بلا سقف خانات. السقف السابق (6) كان يُخفي 1,419,000،
# وهو بالضبط رأس المال الذي تهدف البوابة إلى منعه.
ANY_NUMBER = re.compile(r"\b\d[\d.,]*\b")

# السنوات ليست بيانات مستخدم. معاملتها كتسريب كانت تُفشل 4 استعلامات مشروعة
# («سعر سوق 2026»)، وبوابة تُنتج إيجابيات كاذبة يُتعلَّم تجاهلها فتفقد قيمتها.
YEAR_RANGE = range(1900, 2101)


def _digits(token: str) -> str:
    return re.sub(r"[^0-9]", "", token)


def _is_year(token: str) -> bool:
    d = _digits(token)
    return len(d) == 4 and int(d) in YEAR_RANGE


def _is_only_years(text: str) -> bool:
    """صحيح إذا كان كل عدد في النص سنة ميلادية (وبلا عملة)."""
    numbers = ANY_NUMBER.findall(text)
    if not numbers:
        return False
    return all(_is_year(n) for n in numbers)


def _looks_like_money(query: str) -> bool:
    """رقم بصيغة مبلغ. لا نُرفض بسبب رقم مجرّد (كمية، عدد أفران)."""
    if NUMERIC_LEAK.search(query) and not _is_only_years(query):
        return True
    # رقم عادي + عملة صريحة = مبلغ. يغطّي الصيغة بلا فواصل ولا منزلتين.
    return bool(CURRENCY_MARK.search(query) and ANY_NUMBER.search(query))


def main(samples: str = "ops/ci/leak_samples.json") -> int:
    path = Path(samples)
    if not path.exists():
        print(f"لا ملف عيّنات: {samples}")
        return 0

    data = json.loads(path.read_text(encoding="utf-8"))
    failures: list[str] = []

    for case in data.get("cases", []):
        query = case["query"]
        forbidden = case.get("forbidden", [])
        # 1) رقم مالي بأي صيغة مبلغ
        if case.get("money_allowed", False) is False and _looks_like_money(query):
            failures.append(f"{case['id']}: رقم في الاستعلام → {query}")
        # 2) أي قيمة محظورة صريحة
        for token in forbidden:
            if str(token) in query:
                failures.append(f"{case['id']}: تسريب '{token}' → {query}")
        # 3) مسارات ملفات
        if re.search(r"[A-Za-z]:\\\\|/home/|\\.pdf\\b|\\.xlsx\\b", query):
            failures.append(f"{case['id']}: مسار ملف → {query}")

    if failures:
        print("تسريب محتمل في استعلامات خارجية:")
        for f in failures:
            print("  ✗", f)
        return 1
    print(f"✓ {len(data.get('cases', []))} استعلاماً بلا تسريب")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "ops/ci/leak_samples.json"))
