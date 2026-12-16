"""Minimal MCP stdio client for the OFFICIAL Roblox Studio MCP server (StudioMCP.exe via %LOCALAPPDATA%\\Roblox\\mcp.bat).
Used by `report studio-*` to run places and read console output. Account-touching tools are refused here."""
import json, os, subprocess, threading, queue
from pathlib import Path

# Windows launcher installed by Studio; other OSes (macOS) must point REPORT_STUDIO_MCP at their launcher (not verified by us)
LAUNCHER = Path(os.environ.get("REPORT_STUDIO_MCP") or Path(os.environ.get("LOCALAPPDATA", "")) / "Roblox" / "mcp.bat")
# tools that publish, upload or contact Roblox services: never called by RePort (spec §22, V2 §11)
FORBIDDEN = {"insert_asset", "upload_image", "store_image", "open_cloud_invoke", "submit_feedback", "generate_avatar",
             "generate_mesh", "generate_material", "generate_texture", "generate_scene", "generate_animation",
             "generate_procedural_model", "http_get"}


# local, non-publishing operations RePort uses to build and test places (names from the official server docs)
# Checked against the live server on 2026-12-16 (it exposed these names). execute_luau is deliberately absent:
# arbitrary code could reach HttpService or publishing APIs.
ALLOWED = {"list_roblox_studios", "get_studio_state", "list_place", "open_place", "close_place", "save_place",
           "start_stop_play", "get_console_output", "screen_capture", "inspect_instance", "search_game_tree",
           "script_read", "script_grep", "user_keyboard_input"}


class StudioMCPError(Exception):
    pass


class StudioMCP:
    def __init__(self, timeout=60):
        if not LAUNCHER.exists():
            raise StudioMCPError(f"official Studio MCP launcher not found: {LAUNCHER}")
        self.timeout, self.next_id, self.q = timeout, 0, queue.Queue()
        self.p = subprocess.Popen((["cmd.exe", "/c"] if LAUNCHER.suffix.lower() in (".bat", ".cmd") else []) + [str(LAUNCHER)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, text=True, encoding="utf-8", bufsize=1)
        threading.Thread(target=self._reader, daemon=True).start()
        self.server = self.request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                                  "clientInfo": {"name": "report-engine", "version": "0.1"}})
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def _reader(self):
        for line in self.p.stdout:
            line = line.strip()
            if line.startswith("{"):
                self.q.put(json.loads(line))
        self.q.put(None)

    def _send(self, msg):
        self.p.stdin.write(json.dumps(msg) + "\n"); self.p.stdin.flush()

    def request(self, method, params=None):
        self.next_id += 1; rid = self.next_id
        self._send({"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}})
        while True:
            try:
                msg = self.q.get(timeout=self.timeout)
            except queue.Empty:
                raise StudioMCPError(f"timeout waiting for {method}")
            if msg is None:
                raise StudioMCPError("Studio MCP process exited: " + self.p.stderr.read()[-800:])
            if msg.get("id") == rid:
                if "error" in msg:
                    raise StudioMCPError(f"{method}: {msg['error']}")
                return msg["result"]

    def tools(self):
        return [t["name"] for t in self.request("tools/list")["tools"]]

    def call(self, name, **args):
        if name not in ALLOWED:  # allowlist: unknown/future tools (incl. code execution that could reach HttpService) are refused
            raise StudioMCPError(f"{name} is not on RePort's Studio MCP allowlist {sorted(ALLOWED)}")
        if name in FORBIDDEN:
            raise StudioMCPError(f"{name} touches the Roblox account/cloud; RePort never calls it without explicit user approval")
        res = self.request("tools/call", {"name": name, "arguments": args})
        text = "\n".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text")
        if res.get("isError"):
            raise StudioMCPError(f"{name}: {text[-800:]}")
        return text

    def close(self):
        try:
            self.p.stdin.close(); self.p.wait(5)
        except Exception:
            self.p.kill()

    def __enter__(self): return self
    def __exit__(self, *a): self.close()
