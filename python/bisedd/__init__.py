"""Bisedd Pay API client for Python 3.8+ (standard library only).

The key comes from the environment only: BISEDD_API_KEY (sk_live_... or sk_test_...). Every method matches one
operationId in openapi.json (tests/test_client.py keeps them in step). Amounts are integers in satang.
"""

import hashlib
import hmac
import json
import os
import re
import time
import uuid
import urllib.error
import urllib.parse
import urllib.request

__all__ = ["Bisedd", "BiseddError", "verify_webhook", "OPERATIONS", "API_BASE", "VERSION"]

API_BASE = "https://api.bisedd.com"
VERSION = "0.1.0"

#: operationId -> (python method, HTTP method, path)
OPERATIONS = {
    "getHealth": ("get_health", "GET", "/v1/health"),
    "getAccount": ("get_account", "GET", "/v1/account"),
    "createCheckoutSession": ("create_checkout_session", "POST", "/v1/checkout/sessions"),
    "listCheckoutSessions": ("list_checkout_sessions", "GET", "/v1/checkout/sessions"),
    "getCheckoutSession": ("get_checkout_session", "GET", "/v1/checkout/sessions/{id}"),
    "expireCheckoutSession": ("expire_checkout_session", "POST", "/v1/checkout/sessions/{id}/expire"),
    "submitSessionSlip": ("submit_session_slip", "POST", "/v1/checkout/sessions/{id}/slip"),
    "listPayments": ("list_payments", "GET", "/v1/payments"),
    "getPayment": ("get_payment", "GET", "/v1/payments/{id}"),
    "createRefund": ("create_refund", "POST", "/v1/refunds"),
    "getRefund": ("get_refund", "GET", "/v1/refunds/{id}"),
    "verifySlip": ("verify_slip", "POST", "/v1/slips/verify"),
    "listSlips": ("list_slips", "GET", "/v1/slips"),
    "getSlip": ("get_slip", "GET", "/v1/slips/{id}"),
    "createTestPayment": ("create_test_payment", "POST", "/v1/test/payments"),
}

_ID = {p: re.compile(r"^%s_[0-9a-f]{32}$" % p) for p in ("cs", "py", "rf", "sv")}


class BiseddError(Exception):
    def __init__(self, message, status=0, type="api_error", code=None, param=None, raw=None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.type = type
        self.code = code
        self.param = param
        self.raw = raw


def _check_id(value, prefix):
    if not isinstance(value, str) or not _ID[prefix].match(value):
        raise BiseddError("Expected a %s_ id" % prefix, type="invalid_request_error", param="id")
    return value


def _list_query(limit=None, starting_after=None):
    q = {}
    if limit is not None:
        q["limit"] = str(limit)
    if starting_after is not None:
        q["starting_after"] = str(starting_after)
    return q


def _multipart(fields):
    boundary = "bisedd" + uuid.uuid4().hex
    out = b""
    for name, value in fields.items():
        if value is None:
            continue
        if name == "image":
            data = value if isinstance(value, (bytes, bytearray)) else value.read()
            out += (
                '--%s\r\nContent-Disposition: form-data; name="image"; filename="slip.jpg"\r\n'
                "Content-Type: application/octet-stream\r\n\r\n" % boundary
            ).encode() + bytes(data) + b"\r\n"
        else:
            out += ('--%s\r\nContent-Disposition: form-data; name="%s"\r\n\r\n%s\r\n' % (boundary, name, value)).encode()
    out += ("--%s--\r\n" % boundary).encode()
    return out, "multipart/form-data; boundary=" + boundary


class Bisedd:
    """Server-side client. ``Bisedd()`` reads BISEDD_API_KEY from the environment."""

    def __init__(self, base_url=None, timeout=30, env=None):
        key = (os.environ if env is None else env).get("BISEDD_API_KEY") or ""
        if not re.match(r"^sk_(live|test)_", key):
            raise BiseddError("Set BISEDD_API_KEY (sk_live_... or sk_test_...) in the server's environment", type="authentication_error")
        # A closure, so vars(client), repr() and logging never print the key.
        self._authorization = lambda: "Bearer " + key
        self.base_url = (base_url or API_BASE).rstrip("/")
        self.livemode = key.startswith("sk_live_")
        self.timeout = timeout

    def __repr__(self):  # never print the key
        return "Bisedd(base_url=%r, livemode=%r)" % (self.base_url, self.livemode)

    def _request(self, operation_id, id=None, query=None, body=None, slip=None, idempotency_key=None):
        _, method, path = OPERATIONS[operation_id]
        url = self.base_url + path.replace("{id}", urllib.parse.quote(id or "", safe=""))
        if query:
            url += "?" + urllib.parse.urlencode(query)
        headers = {"Accept": "application/json", "User-Agent": "bisedd-sdk-python/" + VERSION}
        if operation_id != "getHealth":
            headers["Authorization"] = self._authorization()
        if idempotency_key is not None:
            headers["Idempotency-Key"] = str(idempotency_key)
        data = None
        if slip is not None and slip.get("image") is not None:
            data, headers["Content-Type"] = _multipart(slip)
        elif slip is not None or body is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(slip if slip is not None else body).encode()
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as res:
                status, text = res.status, res.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            status, text = e.code, e.read().decode("utf-8", "replace")
        except (urllib.error.URLError, OSError) as e:
            raise BiseddError("Could not reach the Bisedd API: %s" % e, type="api_connection_error")
        try:
            payload = json.loads(text) if text else {}
        except ValueError:
            raise BiseddError("Unexpected response (%d)" % status, status=status, raw=text)
        if status >= 400:
            err = (payload.get("error") or {}) if isinstance(payload, dict) else {}
            raise BiseddError(err.get("message") or "HTTP %d" % status, status=status, type=err.get("type") or "api_error",
                              code=err.get("code"), param=err.get("param"), raw=payload)
        return payload

    def get_health(self):
        return self._request("getHealth")

    def get_account(self):
        return self._request("getAccount")

    def create_checkout_session(self, params, idempotency_key=None):
        """Amounts in satang (590.00 THB = 59000). Pass your order number as idempotency_key."""
        return self._request("createCheckoutSession", body=params, idempotency_key=idempotency_key)

    def list_checkout_sessions(self, limit=None, starting_after=None):
        return self._request("listCheckoutSessions", query=_list_query(limit, starting_after))

    def get_checkout_session(self, id):
        return self._request("getCheckoutSession", id=_check_id(id, "cs"))

    def expire_checkout_session(self, id):
        return self._request("expireCheckoutSession", id=_check_id(id, "cs"))

    def submit_session_slip(self, id, payload=None, image=None, amount=None):
        return self._request("submitSessionSlip", id=_check_id(id, "cs"), slip=_slip(payload, image, amount))

    def list_payments(self, limit=None, starting_after=None):
        return self._request("listPayments", query=_list_query(limit, starting_after))

    def get_payment(self, id):
        return self._request("getPayment", id=_check_id(id, "py"))

    def create_refund(self, params, idempotency_key=None):
        """Records a refund the shop already transferred back; Bisedd issues the credit note."""
        return self._request("createRefund", body=params, idempotency_key=idempotency_key)

    def get_refund(self, id):
        return self._request("getRefund", id=_check_id(id, "rf"))

    def verify_slip(self, payload=None, image=None, amount=None):
        return self._request("verifySlip", slip=_slip(payload, image, amount))

    def list_slips(self, limit=None, starting_after=None):
        return self._request("listSlips", query=_list_query(limit, starting_after))

    def get_slip(self, id):
        return self._request("getSlip", id=_check_id(id, "sv"))

    def create_test_payment(self, params):
        """sk_test_ keys only: pays a test session without a transfer."""
        if self.livemode:
            raise BiseddError("create_test_payment needs an sk_test_ key", type="invalid_request_error")
        return self._request("createTestPayment", body=params)

    def paginate(self, list_method, limit=None, starting_after=None):
        """Every item of a list, page by page (newest first)."""
        fn = getattr(self, list_method)
        while True:
            page = fn(limit=limit, starting_after=starting_after)
            for item in page["data"]:
                yield item
            if not page.get("has_more") or not page["data"]:
                return
            starting_after = page["data"][-1]["id"]


def _slip(payload, image, amount):
    return {k: v for k, v in (("payload", payload), ("image", image), ("amount", amount)) if v is not None}


def verify_webhook(raw_body, signature_header, secret=None, tolerance_seconds=300, now=None, env=None):
    """Check Bisedd-Signature (t=<unix>,v1=<hex>, HMAC-SHA256 of t + "." + raw body) and return the event.

    Pass the raw request body exactly as received. The secret comes from BISEDD_WEBHOOK_SECRET unless given.
    """
    secret = secret or (os.environ if env is None else env).get("BISEDD_WEBHOOK_SECRET")
    if not secret:
        raise BiseddError("Set BISEDD_WEBHOOK_SECRET (whsec_...) in the server's environment", type="signature_verification_error")
    if not isinstance(signature_header, str):
        raise BiseddError("Missing Bisedd-Signature", type="signature_verification_error")
    t, sigs = None, []
    for part in signature_header.split(","):
        k, _, v = part.strip().partition("=")
        if k == "t" and v.isdigit():
            t = int(v)
        elif k == "v1" and re.match(r"^[0-9a-fA-F]{64}$", v):
            sigs.append(v.lower())
    if t is None or not sigs:
        raise BiseddError("Bad Bisedd-Signature", type="signature_verification_error")
    if abs((int(time.time()) if now is None else now) - t) > tolerance_seconds:
        raise BiseddError("Signature timestamp too far from now", type="signature_verification_error")
    body = raw_body.encode("utf-8") if isinstance(raw_body, str) else bytes(raw_body)
    expected = hmac.new(secret.encode("utf-8"), str(t).encode() + b"." + body, hashlib.sha256).hexdigest()
    if not any(hmac.compare_digest(s, expected) for s in sigs):
        raise BiseddError("Signature does not match", type="signature_verification_error")
    return json.loads(body.decode("utf-8"))
