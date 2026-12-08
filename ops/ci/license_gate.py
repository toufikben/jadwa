"""بوابة الترخيص — تفشل عند وجود رخصة غير تجارية في شجرة التبعيات.

لماذا: منتج تجاري يستورد مكتبة AGPL أو CC-BY-NC = مشكلة قانونية حقيقية.
Surya مثلاً GPL-3.0 مع ترخيص تجاري منفصل: يُستخدم فقط إذا اشتُري الترخيص.

تصحيح مهمّ (كان خللاً فعلياً):
    النسخة السابقة قارنت نصّ الرخصة **كاملاً** بعضوية في مجموعة. فحزمة
    برخصة `"BSD-3-Clause AND AGPL-3.0"` تمرّ لأن النصّ ليس في المجموعة.
    التعبيرات المركّبة هي الحالة الطبيعية (numpy: `BSD AND 0BSD AND MIT AND
    Zlib AND CC0`)، لذا الغياب الكامل للمحلّل يعني بوابة لا تحمي من شيء.

    الآن يُحلَّل التعبير وفق دلالته:
      `A AND B` مانعة إن كانت **أي** جهة مانعة (كلتاهما تُشحن).
      `A OR B`  مانعة فقط إن كانت **كلتا** الجهتين مانعتين (يمكن اختيار إحداهما).
    `WITH <exception>` لا يُغيّر حكم المعرّف — يُهمَل بحذر.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

BLOCKING = {
    "AGPL-3.0", "AGPL-3.0-only", "AGPL-3.0-or-later", "AGPL-3.0+",
    "CC-BY-NC-4.0", "CC-BY-NC-SA-4.0", "CC-BY-NC-ND-4.0",
    "CC-BY-NC-3.0", "CC-BY-NC-SA-3.0",
    "BSL-1.1", "SSPL-1.0", "SSPL", "OSL-3.0", "EUPL-1.1", "EUPL-1.2",
    "PROPRIETARY", "UNKNOWN-PROPRIETARY",
}

# استثناءات موثّقة: مكتبة برخصة قوية لكن استخدامها هنا لا يوسّع الترخيص.
DOCUMENTED_EXCEPTIONS = {
    # PyInstaller: GPL مع استثناء صريح يسمح بتوزيع الحزم المبنية به.
    "pyinstaller": "licence exception for bundled bootloader",
    # Surya: GPL-3.0 لكن يُستخدم كخدمة منفصلة، ويُشترى ترخيص تجاري قبل الإطلاق.
    "surya-ocr": "commercial licence purchased before release",
}

_TOKEN = re.compile(r"\(|\)|\bAND\b|\bOR\b|\bWITH\b|[A-Za-z0-9.+\-:]+")

# المقارنة تحتاج حالة موحّدة: المعرّفات في الواقع تأتي بصيغ مختلفة
# (`AGPL-3.0-only` و`AGPL-3.0-ONLY` و`agpl-3.0`). المقارنة الحرفية كانت
# تُفوّت اثنين من ثلاثة — رخصة AGPL تمرّ لأنها كُتبت بحالة أخرى.
_BLOCKING_UPPER = {b.upper() for b in BLOCKING}


def _tokenize(expr: str) -> list[str]:
    return _TOKEN.findall(expr)


class _Parser:
    """محلّل تنازلي بسيط. يعيد `True` إن كان التركيب مانعاً."""

    def __init__(self, tokens: list[str]) -> None:
        self.tokens = tokens
        self.i = 0

    def _peek(self) -> str | None:
        return self.tokens[self.i] if self.i < len(self.tokens) else None

    def _next(self) -> str | None:
        tok = self._peek()
        self.i += 1
        return tok

    def parse(self) -> bool:
        if not self.tokens:
            return False
        return self._expr()

    def _expr(self) -> bool:
        """OR على مستوى أدنى أولوية."""
        value = self._term()
        while self._peek() == "OR":
            self._next()
            right = self._term()
            value = value and right  # مانع فقط إن كان الطرفان مانعين
        return value

    def _term(self) -> bool:
        """AND أعلى أولوية من OR."""
        value = self._factor()
        while self._peek() == "AND":
            self._next()
            right = self._factor()
            value = value or right  # مانع إن كان أي طرف مانعاً
        return value

    def _factor(self) -> bool:
        tok = self._next()
        if tok is None:
            return False
        if tok == "(":
            value = self._expr()
            if self._peek() == ")":
                self._next()
            return value
        if tok in ("AND", "OR", ")"):
            return False
        # `WITH <exception>`: الاستثناء يعدّل التطبيق لا الهوية.
        while self._peek() == "WITH":
            self._next()
            self._next()  # تخطّي المعرّف الاستثنائي
        return tok.upper() in _BLOCKING_UPPER


def is_blocking(license_expr: str) -> bool:
    expr = (license_expr or "").strip()
    if not expr:
        return False
    return _Parser(_tokenize(expr)).parse()


def main(manifest: str) -> int:
    data = json.loads(Path(manifest).read_text(encoding="utf-8"))
    failures: list[str] = []
    unknown: list[str] = []

    for pkg in data.get("packages", []):
        name = pkg.get("name", "").lower()
        lic = (pkg.get("license") or "").strip()
        if name in DOCUMENTED_EXCEPTIONS:
            continue
        if is_blocking(lic):
            failures.append(f"{name}=={pkg.get('version')} → {lic}")
        if not lic and not pkg.get("dev_only"):
            unknown.append(name)

    if failures:
        print("رخصة مانعة:")
        for f in failures:
            print("  ✗", f)
        print("\nإما استبدال الحزمة، أو شراء ترخيص تجاري، أو تسجيل استثناء موثَّق.")
        return 1

    total = len(data.get("packages", []))
    print(f"✓ لا رخص مانعة في {total} حزمة")
    if unknown:
        # لا نفشل: رخصة غائبة ليست مانعة. لكنها تُعلَن — قد تكون مجهولة.
        print(f"  ⚠ {len(unknown)} حزمة برخصة غير معلنة: {', '.join(unknown[:8])}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "ops/ci/licenses.json"))
