"""
ERP Analytics MCP Server
Run: python3 mcp/server.py   (SSE transport, http://127.0.0.1:5006/sse by default)

Tools are generated from the SHARED spec in ../ai_tools.py — the exact same
definitions the chat backend uses. Adding a tool there exposes it here too.

Security:
  - Binds to 127.0.0.1 unless MCP_HOST is set. These tools expose salary and
    PII analytics — never bind to 0.0.0.0 without also setting MCP_AUTH_TOKEN.
  - If MCP_AUTH_TOKEN is set, every request must carry
    "Authorization: Bearer <token>".
  - Calls to the ERP API authenticate with ERP_API_TOKEN (a service JWT minted
    via `python -m api.auth mint-service-token`), which ai_tools picks up.

NOTE: ai_tools is loaded by file path (not via sys.path) on purpose. This local
folder is named `mcp/`, so putting the repo root on sys.path would shadow the
installed `mcp` library (namespace collision) and break fastmcp.
"""

import os
import inspect
import importlib.util
from typing import Optional

from fastmcp import FastMCP
from fastmcp.tools import Tool

# ── load the shared tool spec by absolute path (avoids `mcp` shadowing) ──
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location("ai_tools", os.path.join(_ROOT, "ai_tools.py"))
ai_tools = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ai_tools)

mcp = FastMCP("ERP Analytics")

_PYTYPES = {"string": str, "integer": int, "number": float, "boolean": bool, "array": list, "object": dict}


def _make_tool_fn(spec: dict):
    """Build an async fn with a real signature derived from the spec's JSON schema,
    so fastmcp generates a correct input schema. Body delegates to ai_tools.call_tool."""
    props = spec["parameters"].get("properties", {})
    required = set(spec["parameters"].get("required", []))
    sig_params = []
    annotations = {}
    for pname, pschema in props.items():
        pytype = _PYTYPES.get(pschema.get("type"), str)
        if pname in required:
            ann, default = pytype, inspect.Parameter.empty
        else:
            ann, default = Optional[pytype], None
        sig_params.append(inspect.Parameter(pname, inspect.Parameter.KEYWORD_ONLY, default=default, annotation=ann))
        annotations[pname] = ann

    name = spec["name"]

    async def _fn(**kwargs):
        return await ai_tools.call_tool(name, kwargs)

    _fn.__name__ = name
    _fn.__doc__ = spec["description"]
    _fn.__signature__ = inspect.Signature(sig_params)
    _fn.__annotations__ = {**annotations, "return": dict}
    return _fn


for _spec_item in ai_tools.TOOL_SPECS:
    mcp.add_tool(Tool.from_function(
        _make_tool_fn(_spec_item),
        name=_spec_item["name"],
        description=_spec_item["description"],
    ))


class _BearerGate:
    """Minimal ASGI middleware: reject requests lacking the shared bearer token."""

    def __init__(self, app, token: str):
        self.app = app
        self.expected = f"Bearer {token}".encode()

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            headers = dict(scope.get("headers") or [])
            if headers.get(b"authorization") != self.expected:
                await send({
                    "type": "http.response.start", "status": 401,
                    "headers": [(b"content-type", b"application/json")],
                })
                await send({"type": "http.response.body", "body": b'{"error": "unauthorized"}'})
                return
        await self.app(scope, receive, send)


if __name__ == "__main__":
    import uvicorn

    host = os.environ.get("MCP_HOST", "127.0.0.1")
    port = int(os.environ.get("MCP_PORT", "5006"))
    auth_token = os.environ.get("MCP_AUTH_TOKEN", "")

    if host not in ("127.0.0.1", "localhost") and not auth_token:
        raise SystemExit(
            "Refusing to bind MCP server to a non-loopback address without "
            "MCP_AUTH_TOKEN set — these tools expose salary/PII analytics."
        )

    print(f"Registered {len(ai_tools.TOOL_SPECS)} ERP analytics tools.")
    app = mcp.http_app(transport="sse")
    if auth_token:
        app = _BearerGate(app, auth_token)
    uvicorn.run(app, host=host, port=port)
