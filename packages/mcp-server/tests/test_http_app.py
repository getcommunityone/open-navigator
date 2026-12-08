import pytest
from starlette.testclient import TestClient

from navigator_mcp.http_app import build_http_app
from navigator_mcp.server import build_server

pytest.importorskip("core_lib.http.ratelimit")

INIT = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "t", "version": "0"},
    },
}
# The SDK refuses Host headers other than the bound host (DNS rebinding protection).
BASE = "http://127.0.0.1:8765"
HEADERS = {
    "Accept": "application/json, text/event-stream",
    "Content-Type": "application/json",
}


def test_http_app_limits_per_ip_and_blocks(monkeypatch):
    monkeypatch.setenv("MCP_RATE_LIMIT_DEFAULT", "2/minute")
    monkeypatch.setenv("MCP_IP_BLOCKLIST", "198.51.100.0/24")
    app = build_http_app(build_server(api=object()))
    with TestClient(app, base_url=BASE, client=("203.0.113.7", 1000)) as c:
        codes = [
            c.post("/mcp", json=INIT, headers=HEADERS).status_code for _ in range(3)
        ]
        assert codes == [200, 200, 429]
        r = c.post("/mcp", json=INIT, headers=HEADERS)
        assert r.headers["retry-after"] and r.json()["error"] == "rate_limited"
    # A new app: the SDK session manager runs once per instance.
    blocked = build_http_app(build_server(api=object()))
    with TestClient(blocked, base_url=BASE, client=("198.51.100.4", 1000)) as c:
        assert c.post("/mcp", json=INIT, headers=HEADERS).status_code == 403
