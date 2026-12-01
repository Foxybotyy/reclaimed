"""Minimal client for the Unreal Editor MCP server (streamable HTTP, JSON-RPC).

usage:
  python mcpcall.py <toolset> <tool> '<json args>'
  python mcpcall.py --script file.py          # runs ProgrammaticToolset.execute_tool_script with the file's content
"""
import json
import sys
import urllib.request

URL = "http://127.0.0.1:8000/mcp"
HDR = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}


def post(body, session=None):
    h = dict(HDR)
    if session:
        h["Mcp-Session-Id"] = session
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers=h, method="POST")
    with urllib.request.urlopen(req, timeout=600) as r:
        sid = r.headers.get("Mcp-Session-Id") or session
        raw = r.read().decode("utf-8", "replace")
    if not raw.strip():
        return None, sid
    if raw.lstrip().startswith("{"):
        return json.loads(raw), sid
    msg = None
    for line in raw.splitlines():  # server-sent events
        if line.startswith("data:"):
            try:
                msg = json.loads(line[5:].strip())
            except ValueError:
                pass
    return msg, sid


def call(toolset, tool, args):
    init, sid = post({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                      "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "reclaimed-cli", "version": "1"}}})
    post({"jsonrpc": "2.0", "method": "notifications/initialized"}, sid)
    res, _ = post({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                   "params": {"name": "call_tool", "arguments": {"toolset_name": toolset, "tool_name": tool, "arguments": args}}}, sid)
    if res is None:
        return None
    if "error" in res:
        raise SystemExit("ERROR " + json.dumps(res["error"])[:2000])
    out = res.get("result", {})
    texts = [c.get("text", "") for c in out.get("content", []) if c.get("type") == "text"]
    if out.get("isError"):
        raise SystemExit("TOOL ERROR " + "\n".join(texts)[:3000])
    return "\n".join(texts)


if __name__ == "__main__":
    if sys.argv[1] == "--script":
        with open(sys.argv[2], encoding="utf-8") as f:
            code = f.read()
        print(call("editor_toolset.toolsets.programmatic.ProgrammaticToolset", "execute_tool_script", {"script": code}))
    else:
        print(call(sys.argv[1], sys.argv[2], json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}))
