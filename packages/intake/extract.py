"""استخلاص أرقام المستخدم من كلامه — بلا نموذج، بلا اختراع.

المشكلة التي تحلّها:
    المستخدم يكتب أو يقول: «نفتح مخبزة، الإيجار 45 ألف في الشهر، والفرن
    يكلف 900 ألف، ونبيع الخبزة بـ 10 دج».

    إدخال هذه الأرقام يدوياً في 14 حقلاً هو حيث يتوقّف معظم الناس. لكن
    «املأ الحقول بالذكاء الاصطناعي» هو الحلّ الخاطئ: نموذج لغوي يُنتج رقماً
    لم يقله المستخدم، ثم يُدخل في محرّك مالي حتمي، ثم يخرج تقرير يبدو رسمياً
    ويحمل رقماً مُختلقاً. هذا أسوأ من عدم وجود مساعد.

القاعدة هنا (ADR-0004 بصرامة):
    كل قيمة مُستخلَصة تحمل **الاقتباس الحرفي** الذي جاءت منه، وموضعه في النصّ.
    رقم بلا اقتباس موجود حرفياً في المصدر = مرفوض، لا «منخفض الثقة».

    التحقّق بعدها مطابقة نصية، لا ثقة في نموذج: `verify()` يعيد قراءة
    `source[start:end]` ويقارنها بالاقتباس، ثم يُعيد حساب القيمة من الاقتباس.
    مستحيل أن يمرّ رقم لم يُكتب.

لماذا بلا نموذج:
    الاستخلاص من نصّ عربي فيه «ألف» و«مليون» وأرقام هندية (٤٥) مسألة لغوية
    محدودة ويمكن حلّها بقواعد. النموذج اللغوي يُضاف لاحقاً لصياغات أعقد،
    وسيبقى محكوماً بنفس الحارس: لا اقتباس، لا قيمة.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Final, Iterable, Iterator

# ── الأرقام ────────────────────────────────────────────────────────────

_ARABIC_DIGITS: Final = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")

# فاصل آلاف عربي (U+066C) وفاصلة عربية (U+060C).
# لا تُحذف في التطبيع: الحذف يُقصر النصّ فينزاح كل موضع بعد الفاصلة، ويصير
# `start:end` يشير إلى مكان آخر في النصّ الأصلي. تُعالَج داخل تحليل الرقم.
_THOUSANDS_SEP: Final = "٬،,"

# المضاعفات: الكلمة بعد الرقم تُحدّد مقداره.
_MULTIPLIERS: Final[dict[str, Decimal]] = {
    "ألف": Decimal(1_000), "الف": Decimal(1_000), "آلاف": Decimal(1_000),
    "الاف": Decimal(1_000), "ألاف": Decimal(1_000), "ألفا": Decimal(1_000),
    "الفا": Decimal(1_000),
    "مليون": Decimal(1_000_000), "ملايين": Decimal(1_000_000),
    "مليونا": Decimal(1_000_000), "مليوني": Decimal(1_000_000),
    "مليار": Decimal(1_000_000_000), "مليارات": Decimal(1_000_000_000),
    "مائة": Decimal(100), "مئة": Decimal(100),
}

# كلمات كسرية تسبق المضاعف: «نصف مليون»، «ربع مليون».
_FRACTIONS: Final[dict[str, Decimal]] = {
    "نصف": Decimal("0.5"),
    "ربع": Decimal("0.25"),
    "ثلث": Decimal(1) / Decimal(3),
}

# «نصف مليون»، «ربع مليار» — شائعة جداً في تقديرات التكلفة وتخلو من أي رقم.
# لا يلتقطها مسح الأرقام إطلاقاً، فتُهمَل تماماً بلا هذا النمط.
_FRACTION_RE: Final = re.compile(
    r"(نصف|ربع|ثلث)\s+(مليون|ملايين|مليونا|مليوني|ألف|آلاف|ألفا|مليار|مليارات|مائة|مئة|مائة\s*ألف|مئة\s*ألف)"
)

_UNIT_TOKENS: Final = {"دج", "دينار", "دنانير", "da", "dzd"}

# رقم: 1234 أو 1٬234 أو 1,234.56 أو 1.234,56 أو 12.5
# الفواصل العربية (٬ ،) تُقبل كفواصل آلاف: «1٬419٬000» شائعة في الجزائر.
_NUM = r"\d+(?:[.,٬،]\d{3})*(?:[.,٬،]\d+)?"
_NUM_RE: Final = re.compile(_NUM)

# حروف عربية **بلا** التشكيل والترقيم. النطاق الكامل `\u0600-\u06FF` كان
# يضمّ الفاصلة العربية `،` (U+060C) والنقطة `۔` فيصير «ألف،» كلمة واحدة
# لا تُطابق «ألف» — فيُهمَل المضاعف ويُقرأ 45 ألف كـ 45. عيب حقيقي.
_WORD_RE: Final = re.compile(r"[\u0621-\u063A\u0641-\u0652\u0671-\u06D3]+|[A-Za-z]+")

# الحدّ الأعلى المعقول لأي مبلغ في مشروع فردي. ليس حدّاً تقنياً:
# رقم أكبر منه يعني خطأ إدخال (فاصلة في غير موضعها) لا مشروعاً حقيقياً.
_MAX_AMOUNT: Final = Decimal(100_000_000_000)


@dataclass(frozen=True)
class Candidate:
    """رقم مُستخلَص، مُقيَّد باقتباسه.

    `start:end` موضع الاقتباس **الكامل** (الكسر + الرقم + المضاعف + العملة) في
    النصّ الأصلي. بدون هذا الموضع لا يمكن إعادة التحقّق، ولا يمكن للواجهة أن
    تُبرز للمستخدم من أين جاء الرقم.
    """

    value: Decimal
    quote: str
    start: int
    end: int
    field: str | None = None
    label_ar: str = ""

    @property
    def is_plausible(self) -> bool:
        return Decimal(0) < self.value <= _MAX_AMOUNT


def normalize(text: str) -> str:
    """توحيد الأرقام الهندية والعربية إلى ASCII — **بلا تغيير الطول إطلاقاً**.

    المواضع (`start`/`end`) تُحسب على النصّ المُوحَّد، فكل عملية تُغيّر الطول
    تُزيحها عن النصّ الأصلي وتجعل الحارس يعتمد على شيء غير النصّ. لهذا:
    تحويل الأرقام فقط (١↔1 محرف واحد دائماً) — لا حذف، لا دمج، لا تقليم.
    """
    return text.translate(_ARABIC_DIGITS)


def _token_at(text: str, pos: int) -> str | None:
    """الكلمة التالية بعد موضع، متجاهلاً المسافات. قريبة فقط (≤6 محارف)."""
    m = _WORD_RE.search(text, pos)
    if not m:
        return None
    if m.start() - pos > 6:
        return None
    return m.group(0)


def _to_decimal(raw: str) -> Decimal | None:
    """تحويل نصّ رقمي بفواصل متعدّدة الأنماط.

    الغموض الحقيقي: `1.234` تعني 1234 عربياً و1.234 إنجليزياً. نختار الآلاف —
    سعر بثلاث خانات عشرية في تقدير مشروع شبه معدوم، بينما «1.234 مليون»
    بتقدير آلاف رقم شائع. الاختيار موثَّق هنا لأن كليهما لا يمكن إثباته.
    """
    s = raw.strip().rstrip(_THOUSANDS_SEP)
    if not s:
        return None

    seps = [i for i, ch in enumerate(s) if ch in ".,٬،"]
    if not seps:
        try:
            return Decimal(s)
        except InvalidOperation:
            return None

    last = seps[-1]
    tail = s[last + 1:]

    # ثلاث خانات بعد آخر فاصل = آلاف (أو غموض نُحسمه آلافاً).
    if len(tail) == 3 and tail.isdigit():
        digits = re.sub(r"[.,٬،]", "", s)
        try:
            return Decimal(digits)
        except InvalidOperation:
            return None

    # فاصلة عشرية: احذف بقية الفواصل من الرأس.
    head = re.sub(r"[.,٬،]", "", s[:last])
    if not head or not tail.isdigit():
        return None
    try:
        return Decimal(f"{head}.{tail}")
    except InvalidOperation:
        return None


def iter_candidates(text: str) -> Iterator[Candidate]:
    """كل الأرقام في النصّ مع مضاعفاتها واقتباساتها. لا تصنيف بعد."""
    src = normalize(text)

    # اقتباسٌ من النصّ الأصلي يستعمل المواضع نفسها، لأن normalize لا يغيّر الطول.
    for cand in _scan(src):
        yield Candidate(
            value=cand.value,
            quote=text[cand.start:cand.end],
            start=cand.start,
            end=cand.end,
        )


def _scan(src: str) -> Iterator[Candidate]:
    """المسح الفعلي على النصّ المُوحَّد — بالترتيب النصّي.

    مسحان مستقلان ثم دمج مرتَّب:
      1. الكسور بلا أرقام: «نصف مليون»، «ربع مليار». لا تحتوي رقماً، فلا
         يلتقطها مسح الأرقام إطلاقاً — كانت تُهمَل تماماً.
      2. الأرقام مع مضاعفاتها.

    الدمج ضروري لأن ترتيب الـ`yield` يجب أن يطابق ترتيب النصّ؛ وإلا صار
    `verify` يعتمد على ترتيب غير معروف، والواجهة تعرض الأرقام مبعثرة.
    """
    found: list[Candidate] = []
    taken: list[tuple[int, int]] = []

    for m in _FRACTION_RE.finditer(src):
        word, mult = m.group(1), re.sub(r"\s+", "", m.group(2))
        factor = _MULTIPLIERS.get(mult)
        if factor is None:
            continue
        value = _FRACTIONS[word] * factor
        if value == int(value):
            value = Decimal(int(value))
        found.append(
            Candidate(value=value, quote=src[m.start():m.end()], start=m.start(), end=m.end())
        )
        taken.append((m.start(), m.end()))

    consumed_until = -1
    for m in _NUM_RE.finditer(src):
        if m.start() < consumed_until:
            continue
        if any(a <= m.start() < b for a, b in taken):
            continue

        start, end = m.start(), m.end()
        raw = m.group(0).rstrip(_THOUSANDS_SEP)
        end = start + len(raw)
        value = _to_decimal(raw)
        if value is None:
            continue

        factor = Decimal(1)

        # كلمة قبل الرقم: «نصف مليون» ← الكسر سابق، والمضاعف لاحق.
        nxt_after = _token_at(src, end)
        if nxt_after is not None and nxt_after.lower() in _MULTIPLIERS:
            stripped = src[:start].rstrip()
            for word, frac in _FRACTIONS.items():
                if stripped.endswith(word):
                    factor *= frac
                    # الموضع في `src` لا في النسخة المُقلَّمة.
                    start = len(stripped) - len(word)
                    break

        # كلمة بعد الرقم: ألف / مليون / مليار
        if nxt_after is not None:
            mult = _MULTIPLIERS.get(nxt_after.lower())
            if mult is not None:
                factor *= mult
                end = src.index(nxt_after, end) + len(nxt_after)

        # وحدة عملة بعد الرقم أو بعد المضاعف — تُوسّع الاقتباس للدلالة.
        unit_tok = _token_at(src, end)
        if unit_tok is not None and unit_tok.lower() in _UNIT_TOKENS:
            end = src.index(unit_tok, end) + len(unit_tok)

        if factor == 1 and value == 0:
            continue

        found.append(
            Candidate(value=value * factor, quote=src[start:end], start=start, end=end)
        )
        consumed_until = end

    found.sort(key=lambda c: c.start)
    yield from found


# ── التصنيف إلى حقول ───────────────────────────────────────────────────

# (نمط, حقل, تسمية). لا يعتمد الترتيب على الأولوية — `_classify` يحسم
# بالمسافة ثم بطول المطابقة. الأخصّ = الأطول.
_FIELD_RULES: Final[list[tuple[str, str, str]]] = [
    (r"تكلفة\s*(?:ال)?وحدة|كلفة\s*(?:ال)?وحدة", "unit_cost", "تكلفة الوحدة"),
    # «تكلفتنا 3 دج» = تكلفة الوحدة. بلا هذه القاعدة تفوز «نبيع» لأنها أقرب
    # في النافذة، فيُصنَّف هامش الربح سعرَ بيع — قلبٌ للمعنى المالي.
    (r"تكلفتنا|كلفتنا|تكلفة|كلفة", "unit_cost", "تكلفة الوحدة"),
    # «سعر القهوة 80 دج»، «سعر الخبزة» — أي «سعر X».
    (r"سعر\s*(?:ال)?بيع|سعر\s*(?:ال)?وحدة|نبيع|سعر\s+\S+|ثمن\s+\S+|بـ", "price_per_unit", "سعر البيع"),
    (r"إيجار|ايجار|كراء|إسم\s*المحل|اسم\s*المحل", "rent_month", "إيجار شهري"),
    (r"رواتب|أجور|اجور|أجر|راتب|عمال|عامل", "salaries_month", "رواتب شهرية"),
    (r"كهرباء|ماء|غاز|فاتورة", "utilities_month", "كهرباء وماء"),
    (r"تأمين|تامين", "insurance_month", "تأمين"),
    # «التجهيز» و«الفرن» قبل «مليون»: capex.
    (r"رأس\s*(?:ال)?مال|استثمار|عتاد|معدات|أجهزة|اجهزة|فرن|آلة|الة|تجهيز|ديكور", "capex", "رأس المال"),
    (r"مبيعات|مدخول|إيراد|ايراد|رقم\s*(?:ال)?أعمال|دخل", "revenue_month", "إيراد شهري"),
]

# وحدات العدّ **تتبع** العدد في العربية: «10 آلاف خبزة»، «300 قهوة».
# تسبقه لا تدلّ عليه: «ونبيع الخبزة بـ 10» ← خبزة هنا المَبيع لا الوحدة،
# والرقم سعر. وضعها في القواعد السابقة كان يصنّف السعر وحدةً — عيب حقيقي.
_AFTER_RULES: Final[list[tuple[str, str, str]]] = [
    (
        r"وحدات?|وحدة|خبز(?:ة|ات)?|حبة|قطع(?:ة|ات)?|كيلو|كغ|كجم|"
        r"قهوة|قھوة|عصير|وجبة|وجبات|صحن|أطباق|اطباق|"
        r"زبون|زبائن|طلب|طلبات|يومياً|يوميا",
        "units_month",
        "وحدات شهرياً",
    ),
]

_COMPILED_RULES: Final = [
    (re.compile(pat), field, label) for pat, field, label in _FIELD_RULES
]
_COMPILED_AFTER: Final = [
    (re.compile(pat), field, label) for pat, field, label in _AFTER_RULES
]


def _classify(text: str, cand: Candidate) -> tuple[str | None, str]:
    """أقرب كلمة دالّة. «الإيجار 45 ألف» ← rent_month.

    اتجاهان لأن العربية تستخدمهما:
      - **قبل** الرقم: «الإيجار 45 ألف» — الموصوف يسبق الوصف.
      - **بعد** الرقم: «10 آلاف خبزة» — وحدة العدّ تتبع العدد.

    قيد حاسم: النافذة **لا تعبر حدّ جملة** (`.` `،` `؛` `?` `!`). بلا هذا
    القيد، «…التجهيز 2 مليون، سعر القهوة 80 دج» — كلمة «التجهيز» من الجملة
    السابقة تدخل نافذة «80» إن كانت قريبة، فيُصنَّف سعر القهوة رأسَ مال.
    عيب حقيقي شوّه حالة مقهى كاملة.

    قاعدة الحسم بين الاتجاهين:
        إذا التصقت كلمة دالّة **بعد** الرقم مباشرة (فاصل ≤ 4 محارف)، فهي
        الأصحّ دائماً — الالتصاق النحوي أقوى من المسافة الخام.

    ثم: المسافة أولاً، ثم **طول المطابقة** (الأخصّ = الأطول).
    """
    # نافذة «قبل» مقطوعة عند أقرب حدّ جملة.
    window_start = max(0, cand.start - 34)
    window = text[window_start:cand.start]
    for sep in (".", "،", "؛", ";", "?", "!", "\n"):
        cut = window.rfind(sep)
        if cut != -1:
            window = window[cut + 1:]
    # الاقتباس نفسه قد يبدأ بكسر («نصف مليون») — نُبعده عن الكلمات السابقة.
    window = window.rstrip()

    tail = text[cand.end:cand.end + 10]
    stripped = tail.lstrip()

    # 1) كلمة دالّة ملتصقة بعد الرقم — أقوى إشارة ممكنة.
    if stripped:
        gap = len(tail) - len(stripped)
        if gap <= 4:
            for rx, field, label in _COMPILED_AFTER:
                if rx.match(stripped):
                    return field, label

    # 2) كلمة دالّة قبل الرقم.
    best: tuple[int, int, str, str] | None = None  # (مسافة, طول, حقل, تسمية)

    for rx, field, label in _COMPILED_RULES:
        for m in rx.finditer(window):
            distance = len(window) - m.end()
            span = m.end() - m.start()
            key = (distance, -span)
            if best is None or key < (best[0], -best[1]):
                best = (distance, span, field, label)

    if best is not None:
        return best[2], best[3]

    # 3) قاعدة «بعد» فضفاضة: «10 آلاف … خبزة» بفاصل أطول.
    for rx, field, label in _COMPILED_AFTER:
        if rx.search(tail):
            return field, label

    return None, ""


def extract(text: str) -> list[Candidate]:
    """الأرقام المُصنَّفة. أرقام بلا حقل دالّ تُعاد بـ `field=None`.

    لماذا لا تُسقَط: المستخدم قد يكتب «900 ألف للفرن» بترتيب لم نتعامل معه.
    الإسقاط الصامت يُخفي معلومة. الإرجاع بلا تصنيف يعرضها للمستخدم ليُسندها.
    """
    out: list[Candidate] = []
    for c in iter_candidates(text):
        field, label = _classify(text, c)
        out.append(
            Candidate(
                value=c.value,
                quote=c.quote,
                start=c.start,
                end=c.end,
                field=field,
                label_ar=label,
            )
        )
    return out


# ── الحارس ─────────────────────────────────────────────────────────────


class UnverifiedNumber(AssertionError):
    """رقم لم يثبت أنه مكتوب في المصدر."""


def verify(candidates: Iterable[Candidate], source: str) -> None:
    """يرفض أي قيمة لا يقابلها اقتباس حرفي في المصدر.

    أربع فحوص مستقلة:
      1. الاقتباس غير فارغ — لا قيمة «مُعلَّقة».
      2. الاقتباس موجود حرفياً في المصدر (لا حذف، لا تدوير).
      3. موضع `start:end` يشير إلى نفس الاقتباس — يمنع اقتباساً صحيحاً
         منسوباً إلى موضع خاطئ (فيُبرَز للمستخدم سطر لا علاقة له).
      4. إعادة حساب القيمة من الاقتباس تُطابق القيمة المُعلنة — يمنع
         «اقتباس صحيح، قيمة مُختلقة».

    الرابع هو الأهمّ: يمنع نموذجاً (أو خطأ برمجياً) أن يقرأ «45 ألف» ثم
    يُنتج 450000.
    """
    src = normalize(source)
    for c in candidates:
        if not c.quote.strip():
            raise UnverifiedNumber(f"قيمة بلا اقتباس: {c.value}")
        if c.quote not in src:
            raise UnverifiedNumber(f"الاقتباس غير موجود في المصدر: {c.quote!r}")
        if src[c.start:c.end] != c.quote:
            raise UnverifiedNumber(
                f"الموضع {c.start}:{c.end} لا يطابق الاقتباس "
                f"({src[c.start:c.end]!r} ≠ {c.quote!r})"
            )
        recomputed = [x.value for x in iter_candidates(c.quote)]
        if not recomputed:
            raise UnverifiedNumber(f"تعذّرت إعادة حساب الاقتباس: {c.quote!r}")
        if c.value not in recomputed:
            raise UnverifiedNumber(
                f"القيمة {c.value} لا تُشتق من اقتباسها {c.quote!r} "
                f"(المشتق: {recomputed})"
            )


def extract_verified(text: str) -> list[Candidate]:
    """`extract` + `verify` في خطوة واحدة. المسار الذي يجب أن تستخدمه الخدمة."""
    got = extract(text)
    verify(got, text)
    return got
