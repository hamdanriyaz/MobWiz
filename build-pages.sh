#!/usr/bin/env bash
set -eu

: "${MOBWIZ_SUPABASE_URL:?Set MOBWIZ_SUPABASE_URL in the Pages build environment}"
: "${MOBWIZ_SUPABASE_ANON_KEY:?Set MOBWIZ_SUPABASE_ANON_KEY in the Pages build environment}"

mkdir -p dist
cp index.html dist/index.html
MOBWIZ_SUPABASE_URL="$MOBWIZ_SUPABASE_URL" \
MOBWIZ_SUPABASE_ANON_KEY="$MOBWIZ_SUPABASE_ANON_KEY" \
node -e 'process.stdout.write(`window.MOBWIZ_SUPABASE_URL = ${JSON.stringify(process.env.MOBWIZ_SUPABASE_URL)};\nwindow.MOBWIZ_SUPABASE_ANON_KEY = ${JSON.stringify(process.env.MOBWIZ_SUPABASE_ANON_KEY)};\n`)' > dist/config.js
