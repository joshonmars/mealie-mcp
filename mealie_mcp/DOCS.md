# Mealie MCP

This add-on lets Claude read and manage your Mealie recipes, meal plans and
shopping lists. It runs the open-source
[Mealie MCP server](https://github.com/rldiao/mealie-mcp-server) and publishes
it to the internet with Tailscale Funnel, so Claude can reach it from
Anthropic's cloud. Mealie and Home Assistant themselves stay private.

## Before you start

### Tailscale

In the Tailscale admin console:

1. On the **DNS** page, turn on MagicDNS and enable HTTPS certificates.
2. On the **Access controls** page, make sure the policy grants Funnel:

   ```json
   "nodeAttrs": [
     { "target": ["autogroup:member"], "attr": ["funnel"] }
   ]
   ```

3. Under **Settings → Keys**, generate an auth key. It is only needed for the
   first login, because the add-on keeps its Tailscale login in `/data`.

### Mealie

1. Create a user for Claude. Do not make it an admin.
2. Log in as that user and generate an API token from its profile.

## Configuration

| Option | What to enter |
| --- | --- |
| `mealie_url` | How this add-on reaches Mealie. Use the hostname shown on the Mealie add-on's Info page with Mealie's internal port, e.g. `http://xxxxxxxx-mealie:9000`, or the Green's LAN address with the port from Mealie's Network settings. |
| `mealie_api_key` | The API token for the Claude user. |
| `tailscale_auth_key` | The `tskey-auth-…` key. |
| `tailscale_hostname` | The machine name in your tailnet. Defaults to `mealie-mcp`. |
| `secret_path` | Leave blank and the add-on generates a random one and keeps it. |
| `ha_shopping_list` | The Home Assistant to-do entity Claude adds shopping items to. Defaults to `todo.shopping_list`. Leave blank to turn the HA list tools off. Only this one entity is reachable. |
| `denied_tools` | Tool name patterns to remove. The default `delete_*,upload_*` means Claude can add and edit but never delete. |
| `log_level` | Usually `info`. |

## Connecting Claude

1. Start the add-on and open the **Log** tab. It prints a line like
   `https://mealie-mcp.tailXXXX.ts.net/<secret>/mcp`.
2. In Claude, add a custom connector with that URL. Each Claude account that
   should use Mealie adds it separately.
3. In the Tailscale admin console, open the `mealie-mcp` machine's menu and
   choose **Disable key expiry**.

The first request after starting can take a few seconds while Tailscale
fetches the HTTPS certificate.

## Security

Anyone with the connector URL can use these tools, because the MCP endpoint has
no login of its own. Treat the URL like a password. If it leaks, set a new
`secret_path` (or delete `/data/secret_path` by reinstalling) and update the
connector in Claude. A dedicated non-admin Mealie user plus the denied tools
limit what a leaked URL could do.

## Troubleshooting

- **Mealie API health check failed:** `mealie_url` is wrong or Mealie isn't
  running. Check the hostname and port.
- **Enabling Funnel failed:** HTTPS certificates are off or the policy lacks
  the `funnel` attribute.
- **Tailscale login failed:** the auth key has expired or was already used.
  Generate a new one.
