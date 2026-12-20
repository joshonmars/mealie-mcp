# Changelog

## 0.2.0

- Add `get_ha_shopping_list` and `add_ha_shopping_list_items`, which read
  and add to one Home Assistant to-do list (default `todo.shopping_list`)
  through the Supervisor API. Duplicate open items are skipped. Leave
  `ha_shopping_list` blank to turn these tools off.

## 0.1.1

- Pin the Python base image in the Dockerfile, because the Supervisor
  was building on its default image, which has no pip.

## 0.1.0

- First release. Wraps rldiao/mealie-mcp-server at commit `35b629f` with
  Tailscale Funnel, a secret endpoint path and a tool deny list.
