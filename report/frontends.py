"""Frontend API (V5 §31 group A): one registry entry per source language that lowers to UIR.

A frontend is {ext, name, compile(src, module_name) -> (luau | None, uir_doc | None, diagnostics),
reference(entry_path, trace) -> trace, reference_tool (executable name or None), describe}. The pipeline (`report
transform`, `report test`) only talks to this table; adding a language means adding one entry. The C subset keeps
its own path in cli.py (it predates UIR and emits c-ir-0.2)."""
import sys
from . import core, equivalence


def _python(src, name):
    from . import pyfront
    return pyfront.compile_python(src, name)


def _lua(src, name):
    from . import luafront
    return luafront.compile_lua(src, name)


FRONTENDS = {
    ".py": {"name": "python", "compile": _python, "reference": equivalence.run_python_trace, "reference_tool": None,
            "describe": "python (ast) -> UIR dyn-1", "reference_label": lambda: f"CPython {sys.version.split()[0]}"},
    ".lua": {"name": "lua", "compile": _lua, "reference": equivalence.run_lua_trace, "reference_tool": "lua",
             "describe": "lua (own parser) -> UIR dyn-1", "reference_label": lambda: "Lua 5.4 interpreter (pinned in tools.lock.json)"},
}


def for_path(path):
    return FRONTENDS.get(path.suffix.lower())


def missing_tool(fe):
    """Name of the reference interpreter that is not installed, or None."""
    t = fe.get("reference_tool")
    return t if t and not core.which(t) else None
