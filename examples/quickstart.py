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
