"""Check PandasAI-generated Python before it is executed (AST walk, nothing runs)."""
from __future__ import annotations

import ast

from talk_to_data_slackbot.guardrails.violations import GuardrailViolation

_ALLOWED_IMPORTS = {"pandas", "numpy", "datetime", "math", "decimal"}
_FORBIDDEN_NAMES = {
    "eval", "exec", "compile", "open", "input", "getattr", "setattr", "delattr", "globals",
    "locals", "vars", "breakpoint", "os", "sys", "subprocess", "socket", "builtins", "importlib",
}
# Attribute names that lead out of the data-analysis sandbox: module objects reachable from
# pandas/numpy (io, compat, util, ...), process and environment access, code evaluation and
# string formatting (which can walk attributes inside a format string).
_FORBIDDEN_ATTR_NAMES = {
    "io", "compat", "util", "lib", "ctypeslib", "core", "testing", "distutils", "f2py", "ctypes",
    "os", "sys", "subprocess", "system", "popen", "environ", "getenv", "importlib", "builtins",
    "format", "format_map", "eval", "exec", "query", "memmap",
}
# File reading and writing: names starting with any of these are refused.
_FORBIDDEN_ATTR_PREFIXES = ("read_", "save", "load", "genfromtxt", "fromfile", "fromregex", "tofile", "dump", "open")
# Conversions that return data rather than write files.
_SAFE_TO_METHODS = {
    "to_dict", "to_list", "to_numpy", "to_string", "to_datetime", "to_numeric", "to_period",
    "to_timestamp", "to_frame", "to_records", "to_timedelta", "to_pydatetime", "to_pytimedelta", "to_series",
}


def _attribute_forbidden(attr: str) -> bool:
    if attr.startswith("_") or attr in _FORBIDDEN_ATTR_NAMES:
        return True
    if attr.startswith(_FORBIDDEN_ATTR_PREFIXES):
        return True
    return attr.startswith("to_") and attr not in _SAFE_TO_METHODS


def check_code(code: str) -> None:
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        raise GuardrailViolation("generated code is not valid Python") from exc
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for item in node.names:
                if item.name.split(".")[0] not in _ALLOWED_IMPORTS:
                    raise GuardrailViolation(f"import {item.name} is not allowed")
        elif isinstance(node, ast.ImportFrom):
            if node.level or (node.module or "").split(".")[0] not in _ALLOWED_IMPORTS:
                raise GuardrailViolation(f"import from {node.module} is not allowed")
        elif isinstance(node, ast.Name):
            if node.id in _FORBIDDEN_NAMES or node.id.startswith("__"):
                raise GuardrailViolation(f"name {node.id} is not allowed")
        elif isinstance(node, ast.Attribute):
            if _attribute_forbidden(node.attr):
                raise GuardrailViolation(f"attribute {node.attr} is not allowed")
