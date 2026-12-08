"""توليد أنواع TypeScript من OpenAPI — العقد مصدره Python، لا يد مكتوبة.

المشكلة التي يحلّها: نوع TS مكتوب يدوياً ينحرف عن العقد في Python بصمت.
حقل يُضاف في `schemas.py` ولا يُضاف في `types.ts` = `undefined` في الواجهة
بلا خطأ بناء. توليد آلي يجعل الانحراف مستحيلاً.

الاستخدام:
    python ops/ci/gen_types.py           # يكتب apps/ui/src/types.gen.ts
    python ops/ci/gen_types.py --check   # يفشل إن كان الملف قديماً
"""
from __future__ import annotations

import json
import sys
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # feasibility-engine/
OUT = ROOT / "apps" / "ui" / "src"

# ── تحويل مخطط JSON إلى TS ──────────────────────────────────────────

_PRIMITIVES = {
    "string": "string",
    "integer": "number",
    "number": "number",
    "boolean": "boolean",
    "null": "null",
}


def _ref_name(ref: str) -> str:
    return ref.rsplit("/", 1)[-1]


def _is_money(schema: dict) -> bool:
    """Decimal في Pydantic v2 = anyOf[number, string] (± null)، بلا علامة إضافية.

    تحقّقنا من الإخراج الفعلي:
        {"anyOf": [{"type": "number"}, {"type": "string"}], "title": "..."}
    بلا `multipleOf` ولا `pattern` — فلا توجد علامة تُميّزه عن اتحاد `int | str`
    مكتوب يدوياً. ونحن لا نكتب مثل هذا الاتحاد في أي عقد API.

    القاعدة: أي اتحاد {number, string} (±null) = Decimal = مال.
    لو أُضيف لاحقاً اتحاد `int|str` حقيقي، هذا المولّد سيخطئ — واختبار
    `test_gen_types.py` يفشل، فيُعاد النظر بدل أن يمرّ الخطأ صامتاً.
    """
    variants = schema.get("anyOf") or schema.get("oneOf") or []
    if not variants:
        return False
    types = {v.get("type") for v in variants if isinstance(v, dict)}
    return types == {"number", "string"} or types == {"number", "string", "null"}


def _ts_type(schema: dict, defs: dict) -> str:
    if not schema:
        return "unknown"

    if "$ref" in schema:
        return _ref_name(schema["$ref"])

    # المال: Pydantic يُصدر Decimal كـ anyOf[number, string]. JSON لا يحمل
    # Decimal، والخدمة تُرسله نصاً. لو سُمح number، لاستقبلت الواجهة float
    # وأعادته — وهذا يُفسد المال عبر 60 شهراً. نُجبره على string.
    if _is_money(schema):
        return "MoneyString"

    # Union من anyOf/oneOf (Pydantic يُصدر anyOf للاختيارية)
    for key in ("anyOf", "oneOf"):
        if key in schema:
            parts = [_ts_type(s, defs) for s in schema[key]]
            # إزالة تكرار null والاحتفاظ بترتيب معقول
            uniq = list(dict.fromkeys(parts))
            if len(uniq) == 1:
                return uniq[0]
            return " | ".join(uniq)

    if "allOf" in schema:
        # Pydantic يستخدم allOf للوراثة — نأخذ أول مرجع، والباقي يُدمج منطقياً
        parts = [_ts_type(s, defs) for s in schema["allOf"]]
        return " & ".join(parts)

    if "enum" in schema:
        return " | ".join(json.dumps(v, ensure_ascii=False) for v in schema["enum"])

    t = schema.get("type")
    if isinstance(t, list):
        return " | ".join(_PRIMITIVES.get(x, "unknown") for x in t)

    if t == "array":
        inner = _ts_type(schema.get("items", {}), defs)
        return f"({inner})[]" if " " in inner else f"{inner}[]"

    if t == "object" or "properties" in schema:
        props = schema.get("properties") or {}
        if not props:
            extra = schema.get("additionalProperties")
            if isinstance(extra, dict):
                return f"Record<string, {_ts_type(extra, defs)}>"
            return "Record<string, unknown>"
        required = set(schema.get("required") or [])
        lines = []
        for name, sub in props.items():
            opt = "" if name in required else "?"
            lines.append(f"{name}{opt}: {_ts_type(sub, defs)};")
        return "{ " + " ".join(lines) + " }"

    return _PRIMITIVES.get(t or "", "unknown")


def _schema_to_ts(schema: dict, defs: dict, name: str) -> str:
    props = schema.get("properties") or {}
    required = set(schema.get("required") or [])
    doc = schema.get("description")
    out: list[str] = []
    if doc:
        clean = " ".join(str(doc).split())
        out.append(f"/** {clean} */")
    out.append(f"export interface {name} {{")
    for prop, sub in props.items():
        opt = "" if prop in required else "?"
        pdoc = sub.get("description")
        if pdoc:
            out.append(f"  /** {' '.join(str(pdoc).split())} */")
        out.append(f"  {prop}{opt}: {_ts_type(sub, defs)};")
    out.append("}")
    return "\n".join(out)


def main(argv: list[str]) -> int:
    check_only = "--check" in argv

    code = f"""
import sys, json
from pathlib import Path
for p in ({str(ROOT / 'services/engine')!r}, {str(ROOT / 'packages')!r}, {str(ROOT / 'services/api')!r}):
    sys.path.insert(0, p)
from app import app
spec = app.openapi()
# نكتب إلى ملف وسيط بترميز صريح: stdout في Windows يُفسد العربية.
Path({str(ROOT / '.openapi.json')!r}).write_text(
    json.dumps(spec, ensure_ascii=False), encoding='utf-8'
)
print('ok')
"""
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True, text=True, encoding="utf-8", check=False,
        env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"},
    )
    if proc.returncode != 0:
        print("✗ فشل توليد OpenAPI:", proc.stderr[-2000:])
        return 1

    spec_file = ROOT / ".openapi.json"
    spec = json.loads(spec_file.read_text(encoding="utf-8"))
    spec_file.unlink(missing_ok=True)
    schemas = spec.get("components", {}).get("schemas", {})

    chunks = [
        "// ملف مولَّد آلياً — لا تُعدّله باليد.",
        "// المصدر: openapi.json من services/api/app.py عبر ops/ci/gen_types.py",
        "// إعادة التوليد: python ops/ci/gen_types.py",
        "",
        "/* eslint-disable */",
        "",
        "/**",
        " * مبلغ مالي كنصّ عشري — لا رقم JS.",
        " *",
        " * لماذا: JSON لا يحمل Decimal، وfloat في JS يفقد الدقة عند الجمع.",
        " * المال يبقى نصاً حتى الطرف الأخير؛ التحويل إلى Decimal في Python فقط.",
        " */",
        "export type MoneyString = string;",
        "",
    ]

    # الترتيب أبجدي: يمنع فروق git الوهمية عند إعادة التوليد.
    for name in sorted(schemas):
        schema = schemas[name]
        if schema.get("type") == "object" or "properties" in schema:
            chunks.append(_schema_to_ts(schema, schemas, name))
            chunks.append("")

    # مسارات API — تُستخدم في عميل الواجهة بدل نصوص حرّة.
    chunks.append("export const API_PATHS = {")
    for path in sorted(spec.get("paths", {})):
        # مفتاح صالح في TS: لا نستخدم الاختصار {"/x"} لأنه ليس صياغة كائنية.
        key = path.strip("/").replace("/", "_") or "root"
        chunks.append(f"  {key}: {json.dumps(path)},")
    chunks.append("} as const;")
    chunks.append("")

    content = "\n".join(chunks)
    target = OUT / "types.gen.ts"

    if check_only:
        if not target.exists():
            print(f"✗ {target.name} غائب — شغّل المولّد")
            return 1
        if target.read_text(encoding="utf-8") != content:
            print(f"✗ {target.name} قديم — العقد تغيّر ولم تُعِد التوليد")
            return 1
        print(f"✓ {target.name} مطابق للعقد")
        return 0

    OUT.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    print(f"✓ كُتب {target} ({len(schemas)} نوعاً)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
