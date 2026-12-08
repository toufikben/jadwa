"""بوابة العمارة: المحرّك لا يستورد أي مكتبة نماذج لغوية.

هذه أهم بوابة في المستودع. كسرها يعني أن رقماً مالياً قد يمرّ على LLM.
"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

ENGINE_DIR = Path(__file__).resolve().parents[1] / "fe_engine"

FORBIDDEN = {
    "openai", "anthropic", "transformers", "torch", "llama_cpp", "sglang",
    "vllm", "ollama", "langchain", "langgraph", "pydantic_ai", "fastmcp",
    "sentence_transformers", "tiktoken", "huggingface_hub",
}

ALLOWED_EXTERNAL = {
    "__future__", "pydantic", "pyxirr", "numpy", "decimal", "datetime", "typing",
    "hashlib", "json", "math", "dataclasses", "collections", "functools",
    "itertools", "operator", "re", "sys", "os", "pathlib", "enum",
    "abc", "copy", "statistics", "fractions", "numpy_financial",
    "warnings", "contextlib", "types", "string", "time", "uuid",
}


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                found.add(a.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.add(node.module.split(".")[0])
    return found


@pytest.mark.parametrize("path", sorted(ENGINE_DIR.rglob("*.py")), ids=lambda p: p.name)
def test_engine_has_no_llm_imports(path):
    mods = _imports(path)
    violations = mods & FORBIDDEN
    assert not violations, f"{path.name} يستورد {violations} — ممنوع في المحرّك"


@pytest.mark.parametrize("path", sorted(ENGINE_DIR.rglob("*.py")), ids=lambda p: p.name)
def test_engine_only_uses_allowed_external(path):
    mods = _imports(path)
    external = {m for m in mods if m not in ALLOWED_EXTERNAL and m != "fe_engine"}
    assert not external, f"{path.name} يستورد {external} — غير مُدرَج في القائمة المسموحة"


def test_engine_money_path_is_decimal():
    """float مسموح فقط عند حدود pyxirr (IRR لا يقبل Decimal) وفي مونت كارلو المتجهي."""
    calc = (ENGINE_DIR / "calc.py").read_text(encoding="utf-8")
    # كل float() في calc.py يجب أن يقع داخل قسم IRR فقط
    irr_section = calc.split("── IRR")[1].split("── Payback")[0] if "── IRR" in calc else ""
    outside = calc.replace(irr_section, "")
    assert "float(" not in outside, "float() خارج قسم IRR — المال يجب أن يبقى Decimal"
    for name in ("inputs.py", "outputs.py", "taxes.py", "amortize.py", "scenarios.py", "sensitivity.py"):
        src = (ENGINE_DIR / name).read_text(encoding="utf-8")
        assert "float(" not in src, f"{name} يستخدم float — المال Decimal"


def test_engine_has_no_network_calls():
    banned = {"requests", "httpx", "urllib", "aiohttp", "socket"}
    for path in ENGINE_DIR.rglob("*.py"):
        assert not (_imports(path) & banned), f"{path.name} يحاول استخدام الشبكة"
