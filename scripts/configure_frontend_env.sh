#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
TF_DIR="$PROJECT_DIR/infrastructure/terraform"
ENV_FILE="$PROJECT_DIR/frontend/.env.local"

api_url="$(terraform -chdir="$TF_DIR" output -raw api_url)"

test -n "$api_url"
{
  printf 'VITE_API_URL=%s/ask\n' "${api_url%/}"
} > "$ENV_FILE"
chmod 600 "$ENV_FILE"
printf 'Wrote frontend configuration to %s\n' "$ENV_FILE"
