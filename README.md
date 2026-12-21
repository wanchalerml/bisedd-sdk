# Bisedd SDK

Clients for the [Bisedd Pay API](https://bisedd.com/en/features/promptpay-api): PromptPay QR checkout for Thai shops,
games and apps. Customers pay straight into the shop's own PromptPay; Bisedd confirms the transfer, issues the receipt
and calls your webhook. Bisedd never holds the money.

> Status: the JavaScript/TypeScript client (`js/`) and the Python client (`python/bisedd/`) are ready to use from this
> repository; they are not on npm or PyPI yet. The WooCommerce plugin comes next. The two files in `examples/` need no
> client at all.

## Quickstart (about 10 lines)

Create a test key `sk_test_…` in the Bisedd app (Settings › API) and keep it in the `BISEDD_API_KEY` environment
variable of your **server**. Never put a key in browser or mobile app code, and never commit it.

JavaScript / TypeScript (Node 18+, Deno, Bun): [`examples/quickstart.mjs`](examples/quickstart.mjs)

```js
// BISEDD_API_KEY=sk_test_... node quickstart.mjs
const res = await fetch("https://api.bisedd.com/v1/checkout/sessions", {
  method: "POST",
  headers: {
    Authorization: `Bearer ${process.env.BISEDD_API_KEY}`,
    "Content-Type": "application/json",
    "Idempotency-Key": "order-1001",
  },
  body: JSON.stringify({ amount_total: 15000, description: "Order 1001", client_reference_id: "order-1001" }),
});
const session = await res.json();
console.log(session.url); // send the customer here: PromptPay QR payment page
```

Python 3.8+: [`examples/quickstart.py`](examples/quickstart.py)

```python
# BISEDD_API_KEY=sk_test_... python3 quickstart.py
import json, os, urllib.request

req = urllib.request.Request(
    "https://api.bisedd.com/v1/checkout/sessions",
    data=json.dumps({"amount_total": 15000, "description": "Order 1001", "client_reference_id": "order-1001"}).encode(),
    headers={"Authorization": f"Bearer {os.environ['BISEDD_API_KEY']}", "Content-Type": "application/json", "Idempotency-Key": "order-1001"},
    method="POST",
)
with urllib.request.urlopen(req) as res:
    session = json.load(res)
print(session["url"])  # send the customer here: PromptPay QR payment page
```

Amounts are in satang (15000 = 150 THB). Use your order number as `Idempotency-Key` so a double click makes one session.
Before you deliver, confirm from a signature-checked `payment.succeeded` webhook or `GET /v1/checkout/sessions/{id}` on
your server; a customer returning to `success_url` is not proof of payment.

## Clients

Both clients have no dependencies, read the key from `BISEDD_API_KEY` only (there is no argument for it, so a key never
ends up in code), and have one method per `operationId` in [`openapi.json`](openapi.json), a copy of
https://api.bisedd.com/openapi.json that the tests check every method against.

JavaScript / TypeScript (Node 18+, types in `js/index.d.ts`):

```js
import { Bisedd, verifyWebhook } from "./js/index.js"; // from a clone of this repository

const bisedd = new Bisedd(); // BISEDD_API_KEY=sk_test_...
const session = await bisedd.createCheckoutSession(
  { amount_total: 15000, description: "Order 1001", client_reference_id: "order-1001" },
  { idempotencyKey: "order-1001" },
);
// redirect the customer to session.url

// Webhook (BISEDD_WEBHOOK_SECRET=whsec_...): pass the raw body, not parsed JSON.
const event = verifyWebhook(rawBody, req.headers["bisedd-signature"]);
```

Python 3.8+ (`pip install .` from a clone, or put `python/` on the path):

```python
from bisedd import Bisedd, verify_webhook

bisedd = Bisedd()  # BISEDD_API_KEY=sk_test_...
session = bisedd.create_checkout_session(
    {"amount_total": 15000, "description": "Order 1001", "client_reference_id": "order-1001"},
    idempotency_key="order-1001",
)
event = verify_webhook(raw_body, request.headers["Bisedd-Signature"])  # BISEDD_WEBHOOK_SECRET=whsec_...
```

| operationId | JavaScript | Python |
| --- | --- | --- |
| `getHealth` | `getHealth` | `get_health` |
| `getAccount` | `getAccount` | `get_account` |
| `createCheckoutSession` | `createCheckoutSession` | `create_checkout_session` |
| `listCheckoutSessions` | `listCheckoutSessions` | `list_checkout_sessions` |
| `getCheckoutSession` | `getCheckoutSession` | `get_checkout_session` |
| `expireCheckoutSession` | `expireCheckoutSession` | `expire_checkout_session` |
| `submitSessionSlip` | `submitSessionSlip` | `submit_session_slip` |
| `listPayments` | `listPayments` | `list_payments` |
| `getPayment` | `getPayment` | `get_payment` |
| `createRefund` | `createRefund` | `create_refund` |
| `getRefund` | `getRefund` | `get_refund` |
| `verifySlip` | `verifySlip` | `verify_slip` |
| `listSlips` | `listSlips` | `list_slips` |
| `getSlip` | `getSlip` | `get_slip` |
| `createTestPayment` | `createTestPayment` | `create_test_payment` |

Also: `paginate("listPayments")` / `paginate("list_payments")` walks every page; errors are `BiseddError` with `status`,
`type`, `code` and `param`; `createTestPayment` refuses `sk_live_` keys before calling the API. `verifyWebhook` accepts
the two `v1=` signatures Bisedd sends for 24 hours after a secret rotation and rejects timestamps more than 5 minutes off.

Tests: `tests/run-tests.sh` runs both clients against `tests/spec_stub.py`, a local stand-in built from `openapi.json`
that refuses any request the spec does not describe (no network, placeholder keys).

## Links

- Quickstart: https://bisedd.com/en/docs/quickstart (Thai: https://bisedd.com/docs/quickstart)
- OpenAPI 3.1: https://api.bisedd.com/openapi.json
- Full guide (Markdown, Thai): https://api.bisedd.com/docs.md
- Support: support@bisedd.com

## License

[MIT](LICENSE) © 2026 HASHBX GLOBAL COMPANY LIMITED

