"""مُحمِّل الحزم القطرية — النواة العالمية.

الفكرة المعمارية: المحرّك المالي لا يعرف «الجزائر». يعرف فقط عقد
`CountryPack`. حزمة الجزائر ملف بيانات. حزمة فرنسا أو المغرب لاحقاً ملف آخر
بنفس المفاتيح — بلا سطر كود جديد في المحرّك.

القاعدة الصارمة: قيمة حالتها `pending` لا تُستخدم في الإنتاج. النظام يرفض
بدل أن يخمّن. رقم ضريبي مخمَّن في تقرير جدوى = مشورة مالية كاذبة.

الاعتماديات: PyYAML اختياري — إن غاب، نقرأ YAML المبسّط بأنفسنا.
لماذا: المحرّك يجب أن يبقى خفيفاً بلا تبعيات مفاجئة.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal

PACKS_DIR = Path(
    os.environ.get("FE_COUNTRY_PACKS")
    or Path(__file__).resolve().parents[2] / "country_packs"
)

VerificationStatus = Literal["verified", "pending"]


class PackError(Exception):
    """خطأ في الحزمة القطرية — يوقف الإنتاج، لا يُتجاهل."""


# ── قارئ YAML مبسّط ────────────────────────────────────────────────────
# يغطّي ما نستخدمه فقط: خرائط متداخلة، قوائم، سلاسل، أرقام، null، >-
# لا يدّعي أنه YAML كامل. إن احتجنا تعقيداً أكبر، نُضيف PyYAML كتبعية صريحة.


def _strip_comment(line: str) -> str:
    """يحذف التعليقات مع احترام علامات التنصيص."""
    out, quote = [], None
    for ch in line:
        if quote:
            out.append(ch)
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
            out.append(ch)
        elif ch == "#" and (not out or out[-1] in " \t"):
            break
        else:
            out.append(ch)
    return "".join(out).rstrip()


def _scalar(raw: str) -> Any:
    s = raw.strip()
    if s in ("null", "~", ""):
        return None
    if s.lower() in ("true", "false"):
        return s.lower() == "true"
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
        return s[1:-1]
    # خريطة مضمّنة: {rate: "0.05", status: verified}
    if s.startswith("{") and s.endswith("}"):
        return _inline_map(s[1:-1])
    # قائمة مضمّنة: [a, b, c]
    if s.startswith("[") and s.endswith("]"):
        return [_scalar(p) for p in _split_top(s[1:-1], ",") if p.strip()]
    # الأرقام تبقى نصوصاً — التحويل إلى Decimal يتم عند الحاجة،
    # لأن float وسيط يُفسد المال.
    return s


def _split_top(text: str, sep: str) -> list[str]:
    """يُقسّم مع احترام الأقواس والتنصيص."""
    parts, buf, depth, quote = [], [], 0, None
    for ch in text:
        if quote:
            buf.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in "\"'":
            quote = ch
            buf.append(ch)
        elif ch in "{[":
            depth += 1
            buf.append(ch)
        elif ch in "}]":
            depth -= 1
            buf.append(ch)
        elif ch == sep and depth == 0:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    if buf:
        parts.append("".join(buf))
    return parts


def _inline_map(body: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for pair in _split_top(body, ","):
        if not pair.strip():
            continue
        k, _, v = pair.partition(":")
        out[k.strip()] = _scalar(v)
    return out


def _parse_block(lines: list[str], i: int, indent: int) -> tuple[Any, int]:
    """يُعيد (القيمة، السطر التالي)."""
    # قائمة؟
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i < len(lines) and lines[i].lstrip().startswith("- "):
        return _parse_list(lines, i, indent)

    result: dict[str, Any] = {}
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        cur = len(line) - len(line.lstrip())
        if cur < indent:
            break
        if cur > indent:
            raise PackError(f"إزاحة غير متوقّعة في السطر {i + 1}: {line!r}")
        if ":" not in line:
            raise PackError(f"سطر بلا مفتاح في {i + 1}: {line!r}")

        key, _, rest = line.partition(":")
        key = key.strip()
        rest = rest.strip()

        # سلسلة مطويّة >-
        if rest in (">-", ">", "|", "|-"):
            i += 1
            parts: list[str] = []
            while i < len(lines):
                nxt = lines[i]
                if nxt.strip() and (len(nxt) - len(nxt.lstrip())) <= indent:
                    break
                parts.append(nxt.strip())
                i += 1
            joined = " ".join(p for p in parts if p) if rest.startswith(">") else "\n".join(parts)
            result[key] = joined.strip()
            continue

        if rest == "":
            i += 1
            # مفتاح بقيمة كتلة — إما قائمة أو خريطة، أو null
            j = i
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines) and (len(lines[j]) - len(lines[j].lstrip())) > indent:
                result[key], i = _parse_block(lines, i, len(lines[j]) - len(lines[j].lstrip()))
            else:
                result[key] = None
            continue

        result[key] = _scalar(rest)
        i += 1
    return result, i


def _parse_list(lines: list[str], i: int, indent: int) -> tuple[list[Any], int]:
    items: list[Any] = []
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        cur = len(line) - len(line.lstrip())
        if cur < indent or not line.lstrip().startswith("- "):
            break
        if cur > indent:
            raise PackError(f"إزاحة غير متوقّعة في السطر {i + 1}")
        body = line.lstrip()[2:]
        # عنصر خريطة داخل قائمة: "- id: ons"
        if ":" in body and not body.strip().startswith(("\"", "'")):
            # نُعيد بناء سطر المفتاح الأول بإزاحة العنصر
            sub_indent = cur + 2
            sub_lines = [" " * sub_indent + body]
            i += 1
            while i < len(lines):
                nxt = lines[i]
                if not nxt.strip():
                    sub_lines.append(nxt)
                    i += 1
                    continue
                ncur = len(nxt) - len(nxt.lstrip())
                if ncur <= cur:
                    break
                sub_lines.append(nxt)
                i += 1
            val, _ = _parse_block(sub_lines, 0, sub_indent)
            items.append(val)
            continue
        items.append(_scalar(body))
        i += 1
    return items, i


def parse_yaml(text: str) -> dict[str, Any]:
    # نحذف التعليقات في مرور أول — وإلا أُسقطت السطور التعليقية كأخطاء.
    lines = [_strip_comment(line) for line in text.splitlines()]
    value, _ = _parse_block(lines, 0, 0)
    if not isinstance(value, dict):
        raise PackError("جذر الحزمة يجب أن يكون خريطة مفاتيح")
    return value


# ── النموذج ────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class TaxRule:
    """قاعدة ضريبية.

    `rate` قد تكون None: بعض القواعد (IFU) معدّلاتها في جدول `activity_kinds`
    لا في القاعدة نفسها — القاعدة تحمل السقف والحد الأدنى وحالة التحقّق فقط.
    حقل `rate=None` صريح أفضل من معدّل كاذب ليبدو الشكل منتظماً.
    """

    rate: Decimal | None
    status: VerificationStatus
    ceiling: Decimal | None = None
    ceiling_status: VerificationStatus = "verified"
    note: str = ""

    def require_verified(self, path: str) -> None:
        if self.status != "verified":
            raise PackError(
                f"{path}: معدّل {self.rate} لم يُتحقَّق منه (status=pending). "
                "لا يُستخدم رقم ضريبي غير مُتحقَّق في تقرير جدوى."
            )

    def require_ceiling_verified(self, path: str) -> Decimal | None:
        """السقف يُستخدم فقط إن كان مُتحقَّقاً. None يعني «لا سقف معروف»."""
        if self.ceiling is None:
            return None
        if self.ceiling_status != "verified":
            raise PackError(
                f"{path}: السقف {self.ceiling} غير مُتحقَّق (status=pending). "
                "لا يُستخدم سقف قانوني غير مؤكَّد."
            )
        return self.ceiling


@dataclass(frozen=True)
class Program:
    id: str
    name_ar: str
    kind: str
    status: VerificationStatus
    note: str = ""


@dataclass(frozen=True)
class Source:
    id: str
    name: str
    url: str | None
    kind: str
    trust: Literal["high", "medium", "low"]

    @property
    def is_official(self) -> bool:
        return self.kind.startswith("official")


@dataclass(frozen=True)
class CountryPack:
    code: str
    name_ar: str
    currency: str
    currency_symbol: str
    locale: str
    timezone: str
    day_count: Literal["ACT/360", "ACT/365", "30E/360"]
    pack_version: str
    verified_at: str
    taxes: dict[str, TaxRule]
    contributions: dict[str, dict[str, Decimal]] = field(default_factory=dict)
    programs: tuple[Program, ...] = ()
    sources: tuple[Source, ...] = ()
    legal: dict[str, Any] = field(default_factory=dict)
    # الخريطة الخام — يقرأها الجسر للجداول المُعرَّفة (activity_kinds، benchmarks).
    raw: dict[str, Any] = field(default_factory=dict)

    # ── الاستخدام في الإنتاج ──────────────────────────────────────────

    def require_production_ready(self) -> None:
        """يرفض الإنتاج إن كان أي معدّل ضريبي أساسي غير مُتحقَّق."""
        for key in ("ifu", "ibs", "vat"):
            rule = self.taxes.get(key)
            if rule is None:
                raise PackError(f"حزمة {self.code}: معدّل {key} مفقود")
            rule.require_verified(f"{self.code}.taxes.{key}")

    def pending_items(self) -> list[str]:
        """كل ما يحتاج تحقّقاً — يُعرض للمستخدم كتحفّظ، لا يُخفى."""
        out: list[str] = []
        for key, rule in self.taxes.items():
            if rule.status != "verified":
                out.append(f"taxes.{key}")
        for p in self.programs:
            if p.status != "verified":
                out.append(f"programs.{p.id}")
        for key, body in (self.raw.get("contributions") or {}).items():
            if isinstance(body, dict) and str(body.get("status")) != "verified":
                out.append(f"contributions.{key}")
            if isinstance(body, dict):
                for k, v in body.items():
                    if k.endswith("_status") and str(v) != "verified":
                        out.append(f"contributions.{key}.{k[:-7]}")
        for key, body in (self.raw.get("exemptions") or {}).items():
            if isinstance(body, dict) and str(body.get("status")) != "verified":
                out.append(f"exemptions.{key}")
        return out

    def official_sources(self) -> tuple[Source, ...]:
        return tuple(s for s in self.sources if s.is_official)


# ── التحميل ────────────────────────────────────────────────────────────


def _dec(value: Any, path: str) -> Decimal:
    if value is None:
        raise PackError(f"{path}: قيمة مفقودة")
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value))
    except Exception as exc:  # noqa: BLE001
        raise PackError(f"{path}: ليس رقماً — {value!r}") from exc


def _status(raw: Any, path: str) -> VerificationStatus:
    s = str(raw or "").strip().lower()
    if s not in ("verified", "pending"):
        raise PackError(f"{path}: حالة غير معروفة {raw!r} — يجب verified أو pending")
    return s  # type: ignore[return-value]


def _parse_taxes(taxes_raw: Any, pack_code: str) -> dict[str, TaxRule]:
    """يفهم شكلين من القواعد:
      - معدّل واحد: `rate` + `status`
      - معدّلات متعدّدة: `rate_production` / `rate_other` ...
    الشكل الثاني لا يُسقط: نأخذ المعدّل الأعلى كقيمة تحفّظية للعرض،
    لكن الجسر لا يستخدمه — يستخدم جدول `activity_kinds` الصريح.
    """
    taxes: dict[str, TaxRule] = {}
    for key, body in (taxes_raw or {}).items():
        if not isinstance(body, dict):
            raise PackError(f"taxes.{key}: يجب أن يكون خريطة")

        status = _status(body.get("status"), f"taxes.{key}.status")

        ceiling = body.get("ceiling")
        ceiling_status_raw = body.get("ceiling_status", status)

        if "rate" in body:
            ifu_rate = _dec(body.get("rate"), f"taxes.{key}.rate")
        else:
            # معدّلات متعدّدة: نختار الأعلى (تحفّظ) للعرض فقط.
            candidates = {
                k: v
                for k, v in body.items()
                if k.startswith("rate_") and v is not None
            }
            ifu_rate = (
                max(_dec(v, f"taxes.{key}.{k}") for k, v in candidates.items())
                if candidates
                else None
            )

        taxes[key] = TaxRule(
            rate=ifu_rate,
            status=status,
            ceiling=_dec(ceiling, f"taxes.{key}.ceiling") if ceiling is not None else None,
            ceiling_status=_status(ceiling_status_raw, f"taxes.{key}.ceiling_status"),
            note=str(body.get("note_ar") or ""),
        )
    return taxes


def _parse_contributions(raw: Any) -> dict[str, dict[str, Decimal]]:
    """حصص متعدّدة (CNAS مشغّل/أجير، CASNOS أرضية/سقف). لا تُجبر على TaxRule."""
    out: dict[str, dict[str, Decimal]] = {}
    for key, body in (raw or {}).items():
        if not isinstance(body, dict):
            continue
        numeric: dict[str, Decimal] = {}
        for k, v in body.items():
            if v is None:
                continue
            if k == "status" or k.endswith("_status") or k.endswith("_note_ar"):
                continue
            if k in ("note_ar", "floor_from_year_3_note_ar"):
                continue
            try:
                numeric[k] = Decimal(str(v))
            except Exception:  # noqa: BLE001
                continue
        out[key] = numeric
    return out


def load_pack(code: str, packs_dir: Path | None = None) -> CountryPack:
    base = (packs_dir or PACKS_DIR) / code.lower()
    path = base / "pack.yaml"
    if not path.exists():
        raise PackError(f"لا حزمة قطرية في {path}")

    raw = parse_yaml(path.read_text(encoding="utf-8"))

    def need(key: str) -> Any:
        if key not in raw or raw[key] is None:
            raise PackError(f"{path.name}: مفتاح مطلوب مفقود: {key}")
        return raw[key]

    taxes = _parse_taxes(need("taxes"), str(need("code")))
    contributions = _parse_contributions(raw.get("contributions"))

    programs = tuple(
        Program(
            id=str(p["id"]),
            name_ar=str(p.get("name_ar") or ""),
            kind=str(p.get("kind") or ""),
            status=_status(p.get("status"), f"programs.{p['id']}"),
            note=str(p.get("note_ar") or ""),
        )
        for p in (raw.get("programs") or [])
    )

    sources = tuple(
        Source(
            id=str(s["id"]),
            name=str(s.get("name") or ""),
            url=s.get("url"),
            kind=str(s.get("kind") or ""),
            trust=str(s.get("trust") or "low"),  # type: ignore[arg-type]
        )
        for s in (raw.get("sources") or [])
    )

    dc = str(need("day_count"))
    if dc not in ("ACT/360", "ACT/365", "30E/360"):
        raise PackError(f"day_count غير مدعوم: {dc}")

    return CountryPack(
        code=str(need("code")),
        name_ar=str(need("name_ar")),
        currency=str(need("currency")),
        currency_symbol=str(need("currency_symbol")),
        locale=str(need("locale")),
        timezone=str(need("timezone")),
        day_count=dc,  # type: ignore[arg-type]
        pack_version=str(need("pack_version")),
        verified_at=str(need("verified_at")),
        taxes=taxes,
        contributions=contributions,
        programs=programs,
        sources=sources,
        legal=raw.get("legal") or {},
        raw=raw,
    )


def available_packs(packs_dir: Path | None = None) -> list[str]:
    base = packs_dir or PACKS_DIR
    if not base.exists():
        return []
    return sorted(
        d.name.upper()
        for d in base.iterdir()
        if d.is_dir() and (d / "pack.yaml").exists()
    )
