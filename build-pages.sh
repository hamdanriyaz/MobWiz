#!/usr/bin/env bash
set -eu

MOBWIZ_API_URL="${MOBWIZ_API_URL:-}"
mkdir -p dist
cp index.html dist/index.html
printf 'window.MOBWIZ_API_URL = "%s";\n' "${MOBWIZ_API_URL%/}" > dist/config.js
