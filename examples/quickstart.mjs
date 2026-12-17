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
