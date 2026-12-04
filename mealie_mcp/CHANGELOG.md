# Changelog

## 0.1.1

- Pin the Python base image in the Dockerfile, because the Supervisor
  was building on its default image, which has no pip.

## 0.1.0

- First release. Wraps rldiao/mealie-mcp-server at commit `35b629f` with
  Tailscale Funnel, a secret endpoint path and a tool deny list.
