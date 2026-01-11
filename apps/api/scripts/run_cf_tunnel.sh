#!/usr/bin/env bash
set -euo pipefail

if [[ -z "${CF_TOKEN:-}" ]] || [[ -z "${PUBLIC_HOSTNAME:-}" ]] || [[ -z "${LOCAL_PORT:-}" ]]; then
	echo "Usage: CF_TOKEN=<token> PUBLIC_HOSTNAME=<subdomain>.trycloudflare.com LOCAL_PORT=8000 $0"
	exit 2
fi

# Если установлен cloudflared локально:
if command -v cloudflared >/dev/null 2>&1; then
	cloudflared tunnel --edge-ip-version auto --no-autoupdate run --token "$CF_TOKEN" --url http://localhost:"$LOCAL_PORT" --hostname "$PUBLIC_HOSTNAME"
	exit $?
fi

echo "cloudflared not found. Install from https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/"
exit 1
