#!/usr/bin/env bash
# Runs both quickstart examples against tests/stub_server.py (no network, placeholder key) and checks the repo for keys.
set -euo pipefail
cd "$(dirname "$0")/.."
PORT="${STUB_PORT:-38411}"
TMP="$(mktemp -d)"
python3 tests/stub_server.py "$PORT" & STUB=$!
trap 'kill $STUB 2>/dev/null || true; rm -rf "$TMP"' EXIT
for _ in $(seq 1 50); do python3 -c "import socket;socket.create_connection(('127.0.0.1',$PORT),0.2)" 2>/dev/null && break; sleep 0.1; done

node --check examples/quickstart.mjs
python3 -m py_compile examples/quickstart.py && rm -rf examples/__pycache__

for f in quickstart.mjs quickstart.py; do
  grep -q 'https://api.bisedd.com/v1/checkout/sessions' "examples/$f"
  sed "s#https://api.bisedd.com#http://127.0.0.1:$PORT#" "examples/$f" > "$TMP/$f"
done
export BISEDD_API_KEY=sk_test_placeholder NO_PROXY=127.0.0.1 no_proxy=127.0.0.1
test "$(node "$TMP/quickstart.mjs")" = "https://pay.example/cs_test_stub"
test "$(python3 "$TMP/quickstart.py")" = "https://pay.example/cs_test_stub"
echo "examples: ok"

# No real key anywhere in the repo (placeholders like sk_test_... are fine).
if git grep -nE '(sk|pk|rk|whsec)_(live|test)_[A-Za-z0-9]{8,}' -- ':!tests/'; then echo "real-looking key found" >&2; exit 1; fi
grep -q '^MIT License' LICENSE && grep -q 'HASHBX GLOBAL COMPANY LIMITED' LICENSE
node -e 'process.exit(require("./package.json").license === "MIT" ? 0 : 1)'
grep -qx 'license = "MIT"' pyproject.toml
echo "license + secrets: ok"
