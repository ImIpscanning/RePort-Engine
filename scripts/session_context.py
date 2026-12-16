"""Plugin SessionStart hook: prints RePort Engine's rules and tool status as session context. Never fails the session."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
try:
    from report import tooling
    st = tooling.status()
    missing = [n for n, v in st["tools"].items() if v["required"] and not v["installed"]]
    tools = f"tools dir {st['tools_dir']}; missing required: {', '.join(missing) or 'none'}"
except Exception as e:  # hook must never block a session
    tools = f"tool status unavailable ({e.__class__.__name__})"
print("RePort Engine plugin active. Rules: only own/authorized inputs with report.manifest.json; never bypass DRM, "
      "anti-cheat, licensing or encryption; never execute files from a project's input/; never publish or upload to "
      "Roblox without explicit user approval; generated code is not validated code until `report test` passes. "
      f"CLI: `report <command>` (bin/report). {tools}.")
