// JS client against tests/spec_stub.py (driven by openapi.json). Run by tests/run-tests.sh with STUB_URL set.
import { test } from "node:test";
import assert from "node:assert/strict";
import { createHmac } from "node:crypto";
import { readFileSync } from "node:fs";
import { Bisedd, BiseddError, OPERATIONS, verifyWebhook } from "../js/index.js";

const STUB = process.env.STUB_URL;
const spec = JSON.parse(readFileSync(new URL("../openapi.json", import.meta.url), "utf8"));
const env = { BISEDD_API_KEY: "sk_test_placeholder" };
const client = new Bisedd({ baseUrl: STUB, env });
const last = async () => (await fetch(`${STUB}/__last`)).json();
const CS = "cs_" + "0".repeat(32);

test("every operation in openapi.json has a client method with the same method and path, and nothing extra", () => {
  const fromSpec = {};
  for (const [path, item] of Object.entries(spec.paths)) for (const [m, op] of Object.entries(item)) fromSpec[op.operationId] = [m.toUpperCase(), path];
  assert.deepEqual({ ...OPERATIONS }, fromSpec);
  for (const id of Object.keys(fromSpec)) assert.equal(typeof client[id], "function", id);
});

test("the key comes from the environment only and never shows in logs", () => {
  assert.throws(() => new Bisedd({ env: {} }), BiseddError);
  assert.throws(() => new Bisedd({ env: { BISEDD_API_KEY: "pk_test_x" } }), BiseddError);
  assert.ok(!JSON.stringify(client).includes("sk_test_placeholder"));
  assert.ok(!Object.keys(client).includes("_key"));
  assert.equal(new Bisedd({ env: { BISEDD_API_KEY: "sk_live_placeholder" } }).livemode, true);
});

test("createCheckoutSession sends a body the spec accepts, with the idempotency key", async () => {
  const s = await client.createCheckoutSession(
    { amount_total: 15000, description: "Order 1001", client_reference_id: "order-1001", metadata: { order: "1001" }, locale: "en" },
    { idempotencyKey: "order-1001" },
  );
  assert.equal(s.object, "checkout.session");
  const r = await last();
  assert.equal(r.operationId, "createCheckoutSession");
  assert.equal(r.idempotency_key, "order-1001");
  assert.equal(r.body.amount_total, 15000);
  assert.match(r.user_agent, /^bisedd-sdk-js\//);
});

test("line items pass the spec's nested checks; a misspelt field is caught by the stub", async () => {
  await client.createCheckoutSession({ line_items: [{ price_data: { currency: "thb", unit_amount: 5900, product_data: { name: "Tea" } }, quantity: 2 }] });
  await assert.rejects(client.createCheckoutSession({ amount_totl: 1 }), (e) => e instanceof BiseddError && e.status === 400 && /unknown field amount_totl/.test(e.message));
});

test("reads, lists, expire, refunds, slips and test payments all match the spec", async () => {
  assert.equal((await client.getHealth()).ok, false);
  assert.equal((await client.getAccount()).object, "account");
  assert.equal((await client.getCheckoutSession(CS)).id.slice(0, 3), "cs_");
  await client.expireCheckoutSession(CS);
  assert.equal((await last()).path, `/v1/checkout/sessions/${CS}/expire`);
  const page = await client.listPayments({ limit: 2 });
  assert.equal(page.object, "list");
  assert.deepEqual((await last()).query, { limit: "2" });
  await client.getPayment("py_" + "0".repeat(32));
  await client.createRefund({ payment: "py_" + "0".repeat(32), amount: 100, reason: "damaged" }, { idempotencyKey: "rf-1" });
  await client.getRefund("rf_" + "0".repeat(32));
  assert.equal((await client.verifySlip({ payload: "0046000600000101030040220" })).object, "slip");
  await client.listSlips();
  await client.getSlip("sv_" + "0".repeat(32));
  await client.submitSessionSlip(CS, { payload: "0046000600000101030040220" });
  await client.createTestPayment({ checkout_session: CS });
  assert.equal((await last()).operationId, "createTestPayment");
});

test("a slip image goes as multipart/form-data", async () => {
  await client.verifySlip({ image: new Blob([new Uint8Array([0xff, 0xd8, 0xff])], { type: "image/jpeg" }), amount: 15000 });
  const r = await last();
  assert.equal(r.content_type, "multipart/form-data");
  assert.deepEqual(r.body.multipart, ["amount", "image"]);
});

test("getHealth sends no key; ids are checked before any request", async () => {
  await client.getHealth();
  assert.equal((await last()).operationId, "getHealth");
  await assert.rejects(client.getCheckoutSession("../v1/payments"), (e) => e.param === "id");
  await assert.rejects(client.getPayment(CS), (e) => e.param === "id");
});

test("API errors become BiseddError with status, type, code and param", async () => {
  await assert.rejects(client.getCheckoutSession("cs_" + "f".repeat(32)), (e) =>
    e instanceof BiseddError && e.status === 404 && e.type === "invalid_request_error" && e.code === "resource_missing" && e.param === "id");
});

test("createTestPayment refuses live keys without calling the API", async () => {
  const live = new Bisedd({ baseUrl: STUB, env: { BISEDD_API_KEY: "sk_live_placeholder" } });
  await assert.rejects(live.createTestPayment({ checkout_session: CS }), /sk_test_/);
});

test("paginate walks every page with starting_after", async () => {
  const ids = [];
  for await (const s of client.paginate("listCheckoutSessions", { limit: 2 })) ids.push(s.id);
  assert.equal(ids.length, 4);
  assert.equal(new Set(ids).size, 4);
});

test("verifyWebhook: good, rotated, tampered, stale and missing signatures", () => {
  const secret = "whsec_placeholder";
  const body = JSON.stringify({ id: "evt_1", object: "event", type: "payment.succeeded", data: { object: { id: CS } } });
  const t = 1_800_000_000;
  const sig = (s, tt = t, b = body) => createHmac("sha256", s).update(`${tt}.${b}`).digest("hex");
  assert.equal(verifyWebhook(body, `t=${t},v1=${sig(secret)}`, { secret, now: t }).type, "payment.succeeded");
  assert.equal(verifyWebhook(Buffer.from(body), `t=${t},v1=${sig("whsec_old")},v1=${sig(secret)}`, { secret, now: t + 10 }).id, "evt_1");
  assert.equal(verifyWebhook(body, `t=${t},v1=${sig(secret)}`, { env: { BISEDD_WEBHOOK_SECRET: secret }, now: t }).id, "evt_1");
  assert.throws(() => verifyWebhook(body + " ", `t=${t},v1=${sig(secret)}`, { secret, now: t }), /does not match/);
  assert.throws(() => verifyWebhook(body, `t=${t},v1=${sig(secret)}`, { secret, now: t + 301 }), /too far/);
  assert.throws(() => verifyWebhook(body, undefined, { secret, now: t }), /Missing/);
  assert.throws(() => verifyWebhook(body, `t=${t},v1=zz`, { secret, now: t }), /Bad/);
  assert.throws(() => verifyWebhook(body, `t=${t},v1=${sig(secret)}`, { env: {}, now: t }), /BISEDD_WEBHOOK_SECRET/);
});
