"""Local stand-in for api.bisedd.com used by tests/run-examples.sh. Answers POST /v1/checkout/sessions only when the
request carries what the Pay API needs (bearer key, JSON body, Idempotency-Key, amount in satang)."""
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer


class Stub(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))) or b"{}")
        problems = []
        if self.path != "/v1/checkout/sessions":
            problems.append(f"path {self.path}")
        if self.headers.get("Authorization") != "Bearer sk_test_placeholder":
            problems.append("Authorization")
        if self.headers.get("Content-Type") != "application/json":
            problems.append("Content-Type")
        if not self.headers.get("Idempotency-Key"):
            problems.append("Idempotency-Key")
        if not isinstance(body.get("amount_total"), int) or not body.get("description"):
            problems.append("amount_total/description")
        status = 400 if problems else 200
        out = {"error": {"message": ", ".join(problems)}} if problems else {"id": "cs_test_stub", "object": "checkout.session", "url": "https://pay.example/cs_test_stub"}
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(out).encode())

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    HTTPServer(("127.0.0.1", int(sys.argv[1])), Stub).serve_forever()
