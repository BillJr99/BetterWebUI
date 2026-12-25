#!/usr/bin/env bash
# run-smoke-tests.sh — Curl-based smoke tests extracted from
# .github/workflows/ci.yml so they can be invoked from both CI and the unified
# run-all-tests.sh runner.
#
# Usage:
#   ./scripts/run-smoke-tests.sh                 # against http://127.0.0.1:8765
#   BWUI_URL=http://localhost:8080 ./scripts/run-smoke-tests.sh

set -euo pipefail
BASE="${BWUI_URL:-http://127.0.0.1:8765}"

ok()   { echo "  ✓ $*"; }
fail() { echo "  ✗ $*" >&2; exit 1; }

# Every /api/ route needs the key or the browser's session cookie (contract K).
# Sign in once, then send the cookie and the server's own Origin on every call.

# The jar holds a session cookie, so it is owner-only and removed at exit.
COOKIE_JAR="${BWUI_SMOKE_COOKIES:-$(mktemp "${TMPDIR:-/tmp}/bwui-smoke-cookies.XXXXXX")}"
chmod 600 "$COOKIE_JAR" 2>/dev/null || true
trap 'rm -f -- "$COOKIE_JAR"' EXIT INT TERM
# The Origin must be this server's own, or the cookie is refused.

ORIGIN="${BWUI_SMOKE_ORIGIN:-$BASE}"
SERVICE_KEY="${GUI_SERVICE_KEY:-}"

AUTH=()
if [[ -n "$SERVICE_KEY" ]]; then
    # Minting a code changes server state, so it is a POST that carries the key.
    CODE=$(curl -sf -X POST -H "X-Service-Key: $SERVICE_KEY" \
        -H "Content-Type: application/json" -d '{}' "$BASE/api/session/code" \
        | python3 -c "import sys, json; print(json.load(sys.stdin)['code'])") || fail "could not get a sign-in code"
    curl -sf -c "$COOKIE_JAR" -X POST "$BASE/api/session/redeem" \
        -H "Content-Type: application/json" -d "{\"code\":\"$CODE\"}" >/dev/null \
        || fail "could not redeem the sign-in code"
    AUTH=(-b "$COOKIE_JAR" -H "Origin: $ORIGIN")
else
    echo "  note: GUI_SERVICE_KEY is not set; calling the API without a session"
fi

curl_ok() {
    local path="$1"
    curl -sf "${AUTH[@]}" "$BASE$path" >/dev/null || fail "GET $path"
    ok "GET $path"
}

curl_status() {
    local path="$1" expected="$2"
    local got
    got=$(curl -so /dev/null -w "%{http_code}" "${AUTH[@]}" "$BASE$path")
    [[ "$got" == "$expected" ]] || fail "GET $path: expected $expected, got $got"
    ok "GET $path → $got"
}

echo "Smoke tests against $BASE"

# Static
curl_status "/"                            200
curl_status "/static/app.js"               200
curl_status "/static/style.css"            200

# Read-only API
curl_ok "/api/health"
curl_ok "/api/config"
curl_ok "/api/skills"
curl_ok "/api/workspaces"
curl_ok "/api/onboarding/templates"
curl_ok "/api/lint"
curl_ok "/api/branding"
curl_ok "/api/conversations"
curl_ok "/api/conversations/search?q=test"
curl_ok "/api/session/trust"
curl_ok "/api/mcp/registry"
curl_ok "/api/cli/registry"
curl_ok "/api/system-prompts"

# Skill CRUD round-trip
curl -sf "${AUTH[@]}" -X POST "$BASE/api/skills" \
    -H "Content-Type: application/json" \
    -d '{"id":"smoke-skill","name":"Smoke","description":"smoke test","content":"Do smoke things."}' \
    >/dev/null || fail "POST /api/skills"
ok "POST /api/skills"
curl_ok "/api/skills/smoke-skill"
curl -sf "${AUTH[@]}" -X DELETE "$BASE/api/skills/smoke-skill" >/dev/null || fail "DELETE /api/skills/smoke-skill"
ok "DELETE /api/skills/smoke-skill"

# Workspace CRUD round-trip
WID=$(curl -sf "${AUTH[@]}" -X POST "$BASE/api/workspaces" \
    -H "Content-Type: application/json" \
    -d '{"name":"Smoke WS","description":"smoke"}' \
  | python3 -c "import sys, json; print(json.load(sys.stdin)['id'])")
ok "POST /api/workspaces ($WID)"
curl_ok "/api/workspaces/$WID"
curl -sf "${AUTH[@]}" -X DELETE "$BASE/api/workspaces/$WID" >/dev/null || fail "DELETE /api/workspaces/$WID"
ok "DELETE /api/workspaces/$WID"

echo ""
echo "All smoke tests passed."
