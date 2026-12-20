"""Home Assistant add-on entrypoint for the Mealie MCP server.

Starts Tailscale in userspace mode, publishes the MCP endpoint with Tailscale
Funnel, removes denied tools, then runs the upstream Mealie MCP server on a
secret path over streamable HTTP.
"""

import fnmatch
import json
import logging
import os
import secrets
import subprocess
import sys
import time
from pathlib import Path

OPTIONS_FILE = Path("/data/options.json")
TS_STATE_DIR = Path("/data/tailscale")
TS_SOCKET = "/var/run/tailscale/tailscaled.sock"
SECRET_FILE = Path("/data/secret_path")
MCP_PORT = 8765
HA_API = "http://supervisor/core/api"

log = logging.getLogger("addon")


def load_options() -> dict:
    with OPTIONS_FILE.open() as handle:
        return json.load(handle)


def tailscale(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["tailscale", f"--socket={TS_SOCKET}", *args],
        check=check,
        capture_output=True,
        text=True,
    )


def tailscale_status() -> dict:
    result = tailscale("status", "--json", check=False)
    try:
        return json.loads(result.stdout or "{}")
    except json.JSONDecodeError:
        return {}


def start_tailscale(auth_key: str, hostname: str) -> str:
    """Bring Tailscale up, publish the MCP port with Funnel, return the DNS name."""
    TS_STATE_DIR.mkdir(parents=True, exist_ok=True)
    Path(TS_SOCKET).parent.mkdir(parents=True, exist_ok=True)

    subprocess.Popen(
        [
            "tailscaled",
            "--tun=userspace-networking",
            f"--statedir={TS_STATE_DIR}",
            f"--socket={TS_SOCKET}",
        ],
        stdout=sys.stdout,
        stderr=sys.stderr,
    )

    for _ in range(30):
        if tailscale("version", check=False).returncode == 0 and Path(TS_SOCKET).exists():
            break
        time.sleep(1)

    # Give tailscaled a moment to load any saved login before deciding what to do.
    state = ""
    for _ in range(15):
        state = tailscale_status().get("BackendState", "")
        if state in ("Running", "NeedsLogin", "Stopped", "NeedsMachineAuth"):
            break
        time.sleep(1)

    if state == "Running":
        result = tailscale("set", f"--hostname={hostname}", check=False)
    else:
        if not auth_key:
            raise SystemExit("Tailscale is not logged in and no tailscale_auth_key is set.")
        result = tailscale("up", f"--authkey={auth_key}", f"--hostname={hostname}", check=False)
    if result.returncode != 0:
        log.error("Tailscale login failed: %s", (result.stderr or result.stdout).strip())
        raise SystemExit(1)

    status = {}
    for _ in range(60):
        status = tailscale_status()
        if status.get("BackendState") == "Running":
            break
        time.sleep(1)
    else:
        raise SystemExit("Tailscale did not reach the Running state.")

    tailscale("serve", "reset", check=False)
    result = tailscale("funnel", "--bg", str(MCP_PORT), check=False)
    if result.returncode != 0:
        log.error(
            "Enabling Funnel failed. Check that HTTPS certificates are enabled and "
            "the tailnet policy grants the funnel attribute. Details: %s",
            (result.stderr or result.stdout).strip(),
        )
        raise SystemExit(1)

    return status.get("Self", {}).get("DNSName", "").rstrip(".")


def secret_path(configured: str) -> str:
    value = (configured or "").strip().strip("/")
    if value:
        return value
    if SECRET_FILE.exists():
        stored = SECRET_FILE.read_text().strip()
        if stored:
            return stored
    value = secrets.token_urlsafe(24)
    SECRET_FILE.write_text(value)
    return value


def remove_denied_tools(server, patterns: list[str]) -> list[str]:
    manager = server._tool_manager
    names = [tool.name for tool in manager.list_tools()]
    removed = []
    for name in names:
        if any(fnmatch.fnmatch(name, pattern) for pattern in patterns):
            if hasattr(server, "remove_tool"):
                server.remove_tool(name)
            else:
                manager._tools.pop(name, None)
            removed.append(name)
    return removed


def add_ha_list_tools(server, entity_id: str) -> None:
    """Register tools that read and add to one Home Assistant to-do list.

    Uses the Supervisor's Core API proxy, so no HA token needs configuring.
    Only the one entity in the add-on options can be touched.
    """
    import httpx

    token = os.environ.get("SUPERVISOR_TOKEN", "")
    if not token:
        log.warning("No SUPERVISOR_TOKEN; Home Assistant list tools not added.")
        return
    headers = {"Authorization": f"Bearer {token}"}

    async def call(service: str, data: dict, response: bool = False) -> dict:
        url = f"{HA_API}/services/todo/{service}"
        if response:
            url += "?return_response"
        async with httpx.AsyncClient(timeout=20) as client:
            result = await client.post(url, headers=headers, json={"entity_id": entity_id, **data})
            result.raise_for_status()
            return result.json() if response else {}

    async def open_items() -> list[str]:
        body = await call("get_items", {"status": "needs_action"}, response=True)
        items = body.get("service_response", {}).get(entity_id, {}).get("items", [])
        return [item.get("summary", "") for item in items]

    @server.tool(
        name="get_ha_shopping_list",
        description=f"List the items still to buy on the Home Assistant shopping list ({entity_id}).",
    )
    async def get_ha_shopping_list() -> dict:
        return {"list": entity_id, "items": await open_items()}

    @server.tool(
        name="add_ha_shopping_list_items",
        description=(
            f"Add items to the Home Assistant shopping list ({entity_id}). Pass one short "
            "string per item, with any quantity in the text, e.g. '500 g beef mince'. "
            "Items already on the list (same text, ignoring case) are skipped."
        ),
    )
    async def add_ha_shopping_list_items(items: list[str]) -> dict:
        existing = {name.strip().lower() for name in await open_items()}
        added, skipped = [], []
        for raw in items:
            item = raw.strip()
            if not item:
                continue
            if item.lower() in existing:
                skipped.append(item)
                continue
            await call("add_item", {"item": item})
            existing.add(item.lower())
            added.append(item)
        return {"list": entity_id, "added": added, "skipped_already_on_list": skipped}

    log.info("Added Home Assistant list tools for %s", entity_id)


def main() -> None:
    options = load_options()
    level = str(options.get("log_level", "info")).upper()
    logging.basicConfig(level=level, format="%(asctime)s %(name)s %(levelname)s %(message)s")

    dns_name = start_tailscale(
        options.get("tailscale_auth_key", ""),
        options.get("tailscale_hostname", "mealie-mcp"),
    )
    path = secret_path(options.get("secret_path", ""))
    endpoint = f"/{path}/mcp"

    # Upstream server modules (on PYTHONPATH from /opt/upstream/src).
    from server import ServerConfig, create_server

    config = ServerConfig(
        base_url=options["mealie_url"].rstrip("/"),
        api_key=options["mealie_api_key"],
        transport="streamable-http",
        host="127.0.0.1",
        port=MCP_PORT,
        log_level=level,
    )
    server = create_server(config)

    ha_list = str(options.get("ha_shopping_list", "")).strip()
    if ha_list:
        add_ha_list_tools(server, ha_list)

    patterns = [p.strip() for p in str(options.get("denied_tools", "")).split(",") if p.strip()]
    removed = remove_denied_tools(server, patterns)
    log.info("Removed %d denied tools: %s", len(removed), ", ".join(removed) or "none")

    server.settings.streamable_http_path = endpoint
    # Requests arrive through the Tailscale proxy with the ts.net host name, which
    # the SDK's localhost-only DNS rebinding check would reject.
    try:
        from mcp.server.transport_security import TransportSecuritySettings

        server.settings.transport_security = TransportSecuritySettings(
            enable_dns_rebinding_protection=False
        )
    except ImportError:
        pass

    log.info("=" * 60)
    log.info("Connector URL for Claude:")
    log.info("https://%s%s", dns_name or "<machine>.<tailnet>.ts.net", endpoint)
    log.info("Keep this URL private. Anyone who has it can use these tools.")
    log.info("=" * 60)

    server.run(transport="streamable-http")


if __name__ == "__main__":
    main()
