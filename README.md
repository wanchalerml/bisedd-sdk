# Bisedd SDK

Clients for the [Bisedd Pay API](https://bisedd.com/en/features/promptpay-api): PromptPay QR checkout for Thai shops,
games and apps. Customers pay straight into the shop's own PromptPay; Bisedd confirms the transfer, issues the receipt
and calls your webhook. Bisedd never holds the money.

> Status: the JavaScript/TypeScript and Python clients and the WooCommerce plugin are being built. Until then the two
> files in `examples/` are all you need: no packages, standard library only.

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

## Links

- Quickstart: https://bisedd.com/en/docs/quickstart (Thai: https://bisedd.com/docs/quickstart)
- OpenAPI 3.1: https://api.bisedd.com/openapi.json
- Full guide (Markdown, Thai): https://api.bisedd.com/docs.md
- Support: support@bisedd.com

## License

[MIT](LICENSE) © 2026 HASHBX GLOBAL COMPANY LIMITED
