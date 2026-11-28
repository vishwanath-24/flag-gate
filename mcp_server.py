"""
FlagGate MCP (Model Context Protocol) Stdio Tool Server
Allows coding agents (Claude Code, Cursor, Kiro) to propose Flagsmith flag changes
through FlagGate's Pre-Flight Risk Firewall & Human-in-the-Loop approval gate.
"""
import sys
import json
import requests

FLAGGATE_API = "http://localhost:8000"

TOOLS = [
    {
        "name": "flaggate_propose_change",
        "description": "Propose a natural-language Flagsmith feature flag change. Safe Dev changes auto-execute; Production or >20% rollouts pause for human approval.",
        "inputSchema": {
            "type": "object",
            "properties": {"prompt": {"type": "string", "description": "Natural language command, e.g. 'Roll out new_checkout_ui to 50% of Production users'"}},
            "required": ["prompt"],
        },
    },
    {
        "name": "flaggate_emergency_rollback",
        "description": "Immediately disable a feature flag in Production via Flagsmith v2 versioning.",
        "inputSchema": {
            "type": "object",
            "properties": {"feature_name": {"type": "string"}},
            "required": ["feature_name"],
        },
    },
]

def handle_request(req: dict):
    method = req.get("method")
    req_id = req.get("id")
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}}, "serverInfo": {"name": "flaggate-mcp", "version": "1.0.0"}}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        name = req["params"]["name"]
        args = req["params"].get("arguments", {})
        if name == "flaggate_propose_change":
            res = requests.post(f"{FLAGGATE_API}/api/propose", json={"prompt": args["prompt"]}, timeout=10).json()
            return {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": json.dumps(res, indent=2)}]}}
        if name == "flaggate_emergency_rollback":
            res = requests.post(f"{FLAGGATE_API}/api/rollback/{args['feature_name']}?environment=Production", timeout=10).json()
            return {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": json.dumps(res, indent=2)}]}}
    return None

if __name__ == "__main__":
    for line in sys.stdin:
        if not line.strip():
            continue
        resp = handle_request(json.loads(line))
        if resp:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
