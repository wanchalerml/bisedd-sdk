#!/usr/bin/env bash
# JS and Python clients against tests/spec_stub.py, a stand-in built from openapi.json (no network, placeholder keys).
set -euo pipefail
cd "$(dirname "$0")/.."
PORT="${SPEC_STUB_PORT:-38412}"
python3 tests/spec_stub.py "$PORT" openapi.json & STUB=$!
trap 'kill $STUB 2>/dev/null || true; rm -rf python/bisedd/__pycache__ tests/__pycache__' EXIT
for _ in $(seq 1 50); do python3 -c "import socket;socket.create_connection(('127.0.0.1',$PORT),0.2)" 2>/dev/null && break; sleep 0.1; done
export STUB_URL="http://127.0.0.1:$PORT" NO_PROXY=127.0.0.1 no_proxy=127.0.0.1
# The clients must not pick up a real key from the runner's environment.
unset BISEDD_API_KEY BISEDD_WEBHOOK_SECRET
node --test tests/client.test.mjs
python3 -B tests/test_client.py -v
echo "clients: ok"
