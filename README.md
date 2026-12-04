# Mealie MCP add-on for Home Assistant

A Home Assistant add-on that lets Claude manage a self-hosted Mealie instance
(recipes, meal plans and shopping lists) as a custom connector.

It runs [rldiao/mealie-mcp-server](https://github.com/rldiao/mealie-mcp-server)
(MIT licence) pinned to a reviewed commit, and publishes only the MCP endpoint
to the internet with Tailscale Funnel on a secret path. Delete and file-upload
tools are removed by default.

## Install

1. In Home Assistant, go to **Settings → Add-ons → Add-on Store**, open the
   ⋮ menu, choose **Repositories** and add
   `https://github.com/joshonmars/mealie-mcp`.
2. Install **Mealie MCP**, fill in its configuration and start it.
3. Follow the add-on's Documentation tab to connect Claude.

The add-on builds on the device the first time, which takes a few minutes on a
Home Assistant Green.
