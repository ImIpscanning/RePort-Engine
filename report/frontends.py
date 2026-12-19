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


def _cpp(src, name):
    from . import cppfront
    return cppfront.compile_cpp(src, name)


def _js(src, name):
    from . import jsfront
    return jsfront.compile_js(src, name)


def _ts(src, name):
    from . import jsfront
    return jsfront.compile_ts(src, name)


def _cs(src, name):
    from . import csfront
    return csfront.compile_cs(src, name)


def _cs_label():
    from . import csfront
    v = csfront.sdk()
    return f".NET {v['runtime']} (csc from SDK {v['sdk']})" if v else ".NET (not installed)"


def _gd(src, name):
    from . import gdfront
    return gdfront.compile_gd(src, name)


FRONTENDS = {
    ".py": {"name": "python", "compile": _python, "reference": equivalence.run_python_trace, "reference_tool": None,
            "describe": "python (ast) -> UIR dyn-1", "reference_label": lambda: f"CPython {sys.version.split()[0]}"},
    ".lua": {"name": "lua", "compile": _lua, "reference": equivalence.run_lua_trace, "reference_tool": "lua",
             "describe": "lua (own parser) -> UIR dyn-1", "reference_label": lambda: "Lua 5.4 interpreter (pinned in tools.lock.json)"},
    ".cpp": {"name": "cpp", "compile": _cpp, "reference": equivalence.run_cpp_trace, "reference_tool": "clang++",
             "describe": "c++ (clang JSON AST) -> UIR dyn-1",
             "reference_label": lambda: "clang++ (tools/llvm-mingw, real libc++), original source with UB sanitizers trapping"},
    ".js": {"name": "javascript", "compile": _js, "reference": equivalence.run_js_trace, "reference_tool": "node",
            "describe": "javascript (TypeScript compiler API) -> UIR dyn-1", "reference_label": lambda: "node (pinned in tools.lock.json)"},
    ".ts": {"name": "typescript", "compile": _ts, "reference": equivalence.run_ts_trace, "reference_tool": "node",
            "describe": "typescript (TypeScript compiler API, checker types) -> UIR dyn-1",
            "reference_label": lambda: "TypeScript 5.9.3 transpileModule + node (pinned in tools.lock.json)"},
    ".gd": {"name": "gdscript", "compile": _gd, "reference": equivalence.run_gd_trace,
            "reference_tool": "Godot_v4.8-stable_win64_console", "describe": "gdscript (own parser) -> UIR dyn-1",
            "reference_label": lambda: "Godot 4.8-stable headless (tools/godot), original source"},
    ".cs": {"name": "csharp", "compile": _cs, "reference": equivalence.run_cs_trace, "reference_tool": "dotnet",
            "describe": "c# (Roslyn syntax + semantic model) -> UIR dyn-1", "reference_label": _cs_label},
}


def for_path(path):
    return FRONTENDS.get(path.suffix.lower())


def missing_tool(fe):
    """Name of the reference interpreter that is not installed, or None."""
    t = fe.get("reference_tool")
    return t if t and not core.which(t) else None
