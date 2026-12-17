"""Python client against tests/spec_stub.py (driven by openapi.json). Run by tests/run-tests.sh with STUB_URL set."""
import hashlib
import hmac
import json
import os
import sys
import unittest
import urllib.request

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "python"))
from bisedd import OPERATIONS, Bisedd, BiseddError, verify_webhook  # noqa: E402

STUB = os.environ["STUB_URL"]
SPEC = json.load(open(os.path.join(ROOT, "openapi.json")))
ENV = {"BISEDD_API_KEY": "sk_test_placeholder"}
CS = "cs_" + "0" * 32


def last():
    with urllib.request.urlopen(STUB + "/__last") as r:
        return json.load(r)


class ClientTest(unittest.TestCase):
    def setUp(self):
        self.c = Bisedd(base_url=STUB, env=ENV)

    def test_operations_match_openapi(self):
        from_spec = {op["operationId"]: (m.upper(), p) for p, item in SPEC["paths"].items() for m, op in item.items()}
        self.assertEqual({k: (v[1], v[2]) for k, v in OPERATIONS.items()}, from_spec)
        for name, _, _ in OPERATIONS.values():
            self.assertTrue(callable(getattr(self.c, name)), name)

    def test_key_from_env_only_and_hidden(self):
        with self.assertRaises(BiseddError):
            Bisedd(env={})
        with self.assertRaises(BiseddError):
            Bisedd(env={"BISEDD_API_KEY": "pk_test_x"})
        self.assertNotIn("sk_test_placeholder", repr(self.c))
        self.assertNotIn("sk_test_placeholder", json.dumps(vars(self.c), default=str))
        self.assertTrue(Bisedd(env={"BISEDD_API_KEY": "sk_live_placeholder"}).livemode)

    def test_create_checkout_session(self):
        s = self.c.create_checkout_session({"amount_total": 15000, "description": "Order 1001", "client_reference_id": "order-1001"},
                                           idempotency_key="order-1001")
        self.assertEqual(s["object"], "checkout.session")
        r = last()
        self.assertEqual((r["operationId"], r["idempotency_key"], r["body"]["amount_total"]), ("createCheckoutSession", "order-1001", 15000))
        self.assertTrue(r["user_agent"].startswith("bisedd-sdk-python/"))

    def test_misspelt_field_caught(self):
        with self.assertRaises(BiseddError) as e:
            self.c.create_checkout_session({"amount_totl": 1})
        self.assertEqual(e.exception.status, 400)
        self.assertIn("unknown field amount_totl", e.exception.message)

    def test_every_operation(self):
        self.assertEqual(self.c.get_account()["object"], "account")
        self.c.get_health()
        self.c.get_checkout_session(CS)
        self.c.expire_checkout_session(CS)
        self.assertEqual(last()["path"], "/v1/checkout/sessions/%s/expire" % CS)
        self.assertEqual(self.c.list_payments(limit=2)["object"], "list")
        self.assertEqual(last()["query"], {"limit": "2"})
        self.c.get_payment("py_" + "0" * 32)
        self.c.create_refund({"payment": "py_" + "0" * 32, "amount": 100}, idempotency_key="rf-1")
        self.c.get_refund("rf_" + "0" * 32)
        self.assertEqual(self.c.verify_slip(payload="0046000600000101030040220")["object"], "slip")
        self.c.list_slips()
        self.c.get_slip("sv_" + "0" * 32)
        self.c.submit_session_slip(CS, payload="0046000600000101030040220")
        self.c.create_test_payment({"checkout_session": CS})
        self.assertEqual(last()["operationId"], "createTestPayment")

    def test_slip_image_multipart(self):
        self.c.verify_slip(image=b"\xff\xd8\xff", amount=15000)
        r = last()
        self.assertEqual((r["content_type"], r["body"]["multipart"]), ("multipart/form-data", ["amount", "image"]))

    def test_ids_checked_first(self):
        with self.assertRaises(BiseddError) as e:
            self.c.get_checkout_session("../v1/payments")
        self.assertEqual(e.exception.param, "id")

    def test_errors(self):
        with self.assertRaises(BiseddError) as e:
            self.c.get_checkout_session("cs_" + "f" * 32)
        x = e.exception
        self.assertEqual((x.status, x.type, x.code, x.param), (404, "invalid_request_error", "resource_missing", "id"))

    def test_test_payment_refuses_live(self):
        with self.assertRaises(BiseddError):
            Bisedd(base_url=STUB, env={"BISEDD_API_KEY": "sk_live_placeholder"}).create_test_payment({"checkout_session": CS})

    def test_paginate(self):
        ids = [s["id"] for s in self.c.paginate("list_checkout_sessions", limit=2)]
        self.assertEqual(len(set(ids)), 4)

    def test_verify_webhook(self):
        secret, t = "whsec_placeholder", 1800000000
        body = json.dumps({"id": "evt_1", "object": "event", "type": "payment.succeeded", "data": {"object": {}}})

        def sig(s, b=body):
            return hmac.new(s.encode(), ("%d.%s" % (t, b)).encode(), hashlib.sha256).hexdigest()

        self.assertEqual(verify_webhook(body, "t=%d,v1=%s" % (t, sig(secret)), secret=secret, now=t)["id"], "evt_1")
        self.assertEqual(verify_webhook(body.encode(), "t=%d,v1=%s,v1=%s" % (t, sig("whsec_old"), sig(secret)), secret=secret, now=t)["id"], "evt_1")
        self.assertEqual(verify_webhook(body, "t=%d,v1=%s" % (t, sig(secret)), env={"BISEDD_WEBHOOK_SECRET": secret}, now=t)["id"], "evt_1")
        for args, msg in (
            ((body + " ", "t=%d,v1=%s" % (t, sig(secret))), "does not match"),
            ((body, "t=%d,v1=%s" % (t - 301, sig(secret))), "too far"),
            ((body, None), "Missing"),
            ((body, "t=%d,v1=zz" % t), "Bad"),
        ):
            with self.assertRaises(BiseddError) as e:
                verify_webhook(*args, secret=secret, now=t)
            self.assertIn(msg, e.exception.message)
        with self.assertRaises(BiseddError):
            verify_webhook(body, "t=%d,v1=%s" % (t, sig(secret)), env={}, now=t)


if __name__ == "__main__":
    unittest.main()
