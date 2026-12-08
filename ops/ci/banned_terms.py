"""بوابة المصطلحات المحظورة — ADR-0003.

«نسبة نجاح» في أي مكان يصل إلى المستخدم = كسر قرار المنتج.

══ عيب حقيقي في الإصدار السابق ══
البوابة كانت تحجب **كل** ورود للنصّ، ومنها المواضع التي **تنفي** المصطلح
أو تحرّمه: `هذا بديل «احتمال النجاح»`، `لا يوجد حقل «احتمال النجاح»`،
`يجب أن ينفي «احتمال النجاح»`. النتيجة: بوابة لا يمكن إشباعها إلا بحذف
الشرح الذي يمنع المصطلح — أي أن الضمانة تُشترى بمحو سببها.

══ القاعدة الآن ══
1. **معرّفات إنجليزية** (`success_probability` …): تُحجب دائماً. لا سياق
   يبرّر اسم حقل أو متغيّر بهذا الاسم.
2. **عبارات عربية**: تُحجب إلا إذا سبقها في نفس السطر أحد ألفاظ النفي
   أو التحريم (لا، ليس، ليست، بدل، بديل، دون، بدون، ينفي، ننفي، محظور،
   ممنوع، تمنع، تحريم، حظر، رفض). النفي يُقاس على **كلمات كاملة** لا على
   سلسلة حروف: `لا` داخل `الاحتمال` ليست نفياً.
3. **ملفات الوثائق** التي تشرح المنع نفسه مسموحة بالكامل.

الاستخدام:
    python ops/ci/banned_terms.py [root]
    python ops/ci/banned_terms.py --self-test   # يتحقّق من البوابة نفسها
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

# معرّفات برمجية — حجب مطلق، بلا استثناء سياقي.
IDENTIFIER_PATTERNS = [
    r"success_probability",
    r"probability_of_success",
    r"chance_of_success",
    r"likelihood_of_success",
    r"viability_score\s*[:=]\s*\d",
]

# عبارات عربية — تُحجب إلا داخل سياق نفي/تحريم.
ARABIC_PATTERNS = [
    r"نسبة\s*نجاح",
    r"احتمال\s*النجاح",
    r"فرصة\s*النجاح",
    r"نسبة\s*النجاح",
    r"احتمال\s*نجاح",
]

# ألفاظ النفي/التحريم — تُقارن ككلمات كاملة.
NEGATIONS = {
    "لا", "ولا", "لم", "لن", "ليس", "ليست", "بلا", "غير",
    "بدل", "بديل", "دون", "بدون",
    "ينفي", "ننفي", "نفي", "محظور", "ممنوع", "تمنع", "تحريم", "حظر", "رفض",
}

# نافذة البحث قبل المصطلح داخل نفس السطر.
WINDOW = 48

# ملفات يُسمح فيها بالمصطلح: الوثائق التي تشرح المنع نفسه.
ALLOWED_FILES = {
    "banned_terms.py",
    "ADR-0003-no-success-probability.md",
    "feasibility-engine-DZ-arch-ar.md",
    "feasibility-engine-DZ-ui-ar.md",
    "feasibility-engine-DZ-final-brief-ar.md",
    "feasibility-engine-DZ-research-ar.md",
    "feasibility-engine-DZ-roadmap-ar.md",
}

SCAN_DIRS = ("services", "packages", "apps")
SCAN_EXT = {".py", ".ts", ".tsx", ".json", ".yaml", ".yml", ".typ", ".html", ".css"}

_IDENT = [re.compile(p, re.IGNORECASE) for p in IDENTIFIER_PATTERNS]
_ARABIC = [re.compile(p) for p in ARABIC_PATTERNS]
_TOKEN_SPLIT = re.compile(r"[\s«»\"'“”():،.,;|\-–—/\\\[\]{}<>=+*&^%$#@!?~`]+")


def _negated_before(line: str, start: int) -> bool:
    """هل يسبق المصطلح لفظ نفي/تحريم في نافذة محدودة من نفس السطر؟"""
    prefix = line[max(0, start - WINDOW):start]
    return any(tok in NEGATIONS for tok in _TOKEN_SPLIT.split(prefix) if tok)


def check_line(line: str) -> list[str]:
    """يُعيد قائمة الأسباب التي تُحجب بها هذه السطر (فارغة = سليم)."""
    reasons: list[str] = []
    for pat in _IDENT:
        m = pat.search(line)
        if m:
            reasons.append(f"معرّف محظور: {m.group(0)}")
    for pat in _ARABIC:
        for m in pat.finditer(line):
            if not _negated_before(line, m.start()):
                reasons.append(f"عبارة محظورة بلا نفي: {m.group(0)}")
    return reasons


def scan(root: str = ".") -> list[str]:
    base = Path(root)
    hits: list[str] = []
    for d in SCAN_DIRS:
        target = base / d
        if not target.exists():
            continue
        for path in target.rglob("*"):
            if path.suffix not in SCAN_EXT or not path.is_file():
                continue
            if path.name in ALLOWED_FILES:
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            for i, line in enumerate(text.splitlines(), 1):
                for reason in check_line(line):
                    hits.append(f"{path}:{i}: {reason} — {line.strip()[:100]}")
    return hits


def self_test() -> int:
    """يتحقّق أن البوابة تحجب الفعل وتسمح بالنفي — لا العكس."""
    must_block = [
        'return {"success_probability": 0.72}',
        'message = "نسبة نجاح مشروعك 78%"',
        'label = "احتمال النجاح"',
        'card.title = "فرصة النجاح"',
        # النفي في سطر آخر لا يعفي: القاعدة داخل السطر نفسه.
        'note = "احتمال النجاح"',
    ]
    must_allow = [
        '"""هذا بديل «احتمال النجاح»: حساب لا تنبؤ."""',
        '# لا يوجد حقل «احتمال النجاح» في المخرجات.',
        '"""يجب أن ينفي «احتمال النجاح» صراحةً."""',
        'note_ar = "ليست احتمال نجاح، بل نسبة من سيناريوهاتك."',
        'x = 1  # الاحتمال ليس نفياً هنا، لكن لا مصلحة محظورة',
    ]
    failures: list[str] = []
    for line in must_block:
        if not check_line(line):
            failures.append(f"يجب حجبه ولم يُحجب: {line}")
    for line in must_allow:
        reasons = check_line(line)
        if reasons:
            failures.append(f"يجب السماح به وحُجب ({reasons}): {line}")

    if failures:
        print("✗ فشل الاختبار الذاتي للبوابة:")
        for f in failures:
            print("   ", f)
        return 1
    print("✓ الاختبار الذاتي للبوابة: الحجب والنفي كلاهما صحيح")
    return 0


def main(argv: list[str]) -> int:
    if "--self-test" in argv:
        return self_test()
    root = next((a for a in argv if not a.startswith("-")), ".")
    hits = scan(root)
    if hits:
        print("مصطلح محظور (ADR-0003):")
        for h in hits:
            print("  ✗", h)
        return 1
    print("✓ لا مصطلحات محظورة")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
