#!/usr/bin/env bash
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$root"

env_file=${SDCLOUD_ENV_FILE:-.env}
if [[ ! -f "$env_file" ]]; then
  echo "missing $env_file; copy .env.example first" >&2
  exit 1
fi
compose=(docker compose --env-file "$env_file" -f docker-compose.yml -f docker-compose.local.yml)
"${compose[@]}" config --quiet
image=${CADDY_IMAGE:-caddy:2.10.2-alpine@sha256:4c6e91c6ed0e2fa03efd5b44747b625fec79bc9cd06ac5235a779726618e530d}
docker run --rm --network none \
  -e SDCLOUD_LOCAL_SITE_ORIGIN=http://localhost:8080 \
  -e SDCLOUD_LOCAL_APP_ORIGIN=http://app.localhost:8080 \
  -v "$root/deploy/Caddyfile.local:/etc/caddy/Caddyfile:ro" \
  "$image" caddy validate --config /etc/caddy/Caddyfile
printf '%s\n' "local deployment preflight passed; no services were started"
