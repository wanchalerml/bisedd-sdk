// Bisedd Pay API client for Node 18+ (no dependencies). The key comes from the environment only: BISEDD_API_KEY.
// Every method matches one operationId in openapi.json (tests/spec.test.mjs keeps them in step).
import { createHmac, timingSafeEqual } from "node:crypto";

export const API_BASE = "https://api.bisedd.com";
export const VERSION = "0.1.0";

/** operationId → [HTTP method, path]. */
export const OPERATIONS = Object.freeze({
  getHealth: ["GET", "/v1/health"],
  getAccount: ["GET", "/v1/account"],
  createCheckoutSession: ["POST", "/v1/checkout/sessions"],
  listCheckoutSessions: ["GET", "/v1/checkout/sessions"],
  getCheckoutSession: ["GET", "/v1/checkout/sessions/{id}"],
  expireCheckoutSession: ["POST", "/v1/checkout/sessions/{id}/expire"],
  submitSessionSlip: ["POST", "/v1/checkout/sessions/{id}/slip"],
  listPayments: ["GET", "/v1/payments"],
  getPayment: ["GET", "/v1/payments/{id}"],
  createRefund: ["POST", "/v1/refunds"],
  getRefund: ["GET", "/v1/refunds/{id}"],
  verifySlip: ["POST", "/v1/slips/verify"],
  listSlips: ["GET", "/v1/slips"],
  getSlip: ["GET", "/v1/slips/{id}"],
  createTestPayment: ["POST", "/v1/test/payments"],
});

const ID = { cs: /^cs_[0-9a-f]{32}$/, py: /^py_[0-9a-f]{32}$/, rf: /^rf_[0-9a-f]{32}$/, sv: /^sv_[0-9a-f]{32}$/ };

export class BiseddError extends Error {
  constructor(message, { status = 0, type = "api_error", code, param, raw } = {}) {
    super(message);
    this.name = "BiseddError";
    this.status = status;
    this.type = type;
    this.code = code;
    this.param = param;
    this.raw = raw;
  }
}

function checkId(id, prefix) {
  if (typeof id !== "string" || !ID[prefix].test(id)) throw new BiseddError(`Expected a ${prefix}_ id`, { type: "invalid_request_error", param: "id" });
  return id;
}

function listQuery(params = {}) {
  const q = new URLSearchParams();
  if (params.limit !== undefined) q.set("limit", String(params.limit));
  if (params.starting_after !== undefined) q.set("starting_after", String(params.starting_after));
  return q;
}

/** A slip as JSON ({ payload, amount }) or, with an image (Blob/File), as multipart/form-data. */
function slipBody(slip = {}) {
  if (slip.image === undefined) return { json: slip };
  const form = new FormData();
  for (const [k, v] of Object.entries(slip)) {
    if (v === undefined) continue;
    if (k === "image") form.set("image", v, v.name ?? "slip.jpg");
    else form.set(k, String(v));
  }
  return { form };
}

export class Bisedd {
  /**
   * @param {{ baseUrl?: string, fetch?: typeof fetch, timeoutMs?: number, env?: Record<string, string | undefined> }} [options]
   */
  constructor(options = {}) {
    const env = options.env ?? process.env;
    const key = env.BISEDD_API_KEY;
    if (!key || !/^sk_(live|test)_/.test(key)) {
      throw new BiseddError("Set BISEDD_API_KEY (sk_live_… or sk_test_…) in the server's environment", { type: "authentication_error" });
    }
    // Kept out of enumerable fields so it never shows up in console.log / JSON.stringify of the client.
    Object.defineProperty(this, "_key", { value: key, enumerable: false });
    this.baseUrl = (options.baseUrl ?? API_BASE).replace(/\/+$/, "");
    this.livemode = key.startsWith("sk_live_");
    this._fetch = options.fetch ?? globalThis.fetch;
    this._timeoutMs = options.timeoutMs ?? 30000;
  }

  async _request(operationId, { id, query, json, form, idempotencyKey } = {}) {
    const [method, template] = OPERATIONS[operationId];
    let url = this.baseUrl + template.replace("{id}", id === undefined ? "" : encodeURIComponent(id));
    if (query && [...query].length) url += `?${query}`;
    const headers = { Accept: "application/json", "User-Agent": `bisedd-sdk-js/${VERSION}` };
    if (operationId !== "getHealth") headers.Authorization = `Bearer ${this._key}`;
    if (idempotencyKey !== undefined) headers["Idempotency-Key"] = String(idempotencyKey);
    let body;
    if (form) body = form;
    else if (json !== undefined) {
      headers["Content-Type"] = "application/json";
      body = JSON.stringify(json);
    }
    let res;
    try {
      res = await this._fetch(url, { method, headers, body, signal: AbortSignal.timeout(this._timeoutMs) });
    } catch (e) {
      throw new BiseddError(`Could not reach the Bisedd API: ${e?.message ?? e}`, { type: "api_connection_error" });
    }
    const text = await res.text();
    let data;
    try {
      data = text ? JSON.parse(text) : {};
    } catch {
      throw new BiseddError(`Unexpected response (${res.status})`, { status: res.status, raw: text });
    }
    if (!res.ok) {
      const e = data?.error ?? {};
      throw new BiseddError(e.message ?? `HTTP ${res.status}`, { status: res.status, type: e.type, code: e.code, param: e.param, raw: data });
    }
    return data;
  }

  async getHealth() { return this._request("getHealth"); }
  async getAccount() { return this._request("getAccount"); }

  /** Amounts are integers in satang (590.00 THB = 59000). Pass your order number as idempotencyKey. */
  async createCheckoutSession(params, { idempotencyKey } = {}) { return this._request("createCheckoutSession", { json: params ?? {}, idempotencyKey }); }
  async listCheckoutSessions(params) { return this._request("listCheckoutSessions", { query: listQuery(params) }); }
  async getCheckoutSession(id) { return this._request("getCheckoutSession", { id: checkId(id, "cs") }); }
  async expireCheckoutSession(id) { return this._request("expireCheckoutSession", { id: checkId(id, "cs") }); }
  async submitSessionSlip(id, slip) { return this._request("submitSessionSlip", { id: checkId(id, "cs"), ...slipBody(slip) }); }

  async listPayments(params) { return this._request("listPayments", { query: listQuery(params) }); }
  async getPayment(id) { return this._request("getPayment", { id: checkId(id, "py") }); }

  /** Records a refund the shop already transferred back; Bisedd issues the credit note. */
  async createRefund(params, { idempotencyKey } = {}) { return this._request("createRefund", { json: params, idempotencyKey }); }
  async getRefund(id) { return this._request("getRefund", { id: checkId(id, "rf") }); }

  async verifySlip(slip) { return this._request("verifySlip", slipBody(slip)); }
  async listSlips(params) { return this._request("listSlips", { query: listQuery(params) }); }
  async getSlip(id) { return this._request("getSlip", { id: checkId(id, "sv") }); }

  /** sk_test_ keys only: pays a test session without a transfer. */
  async createTestPayment(params) {
    if (this.livemode) throw new BiseddError("createTestPayment needs an sk_test_ key", { type: "invalid_request_error" });
    return this._request("createTestPayment", { json: params });
  }

  /** Every item of a list, page by page (newest first). */
  async *paginate(listMethod, params = {}) {
    let starting_after = params.starting_after;
    for (;;) {
      const page = await this[listMethod]({ ...params, starting_after });
      for (const item of page.data) yield item;
      if (!page.has_more || page.data.length === 0) return;
      starting_after = page.data[page.data.length - 1].id;
    }
  }
}

/**
 * Checks a webhook's Bisedd-Signature (t=<unix>,v1=<hex>, HMAC-SHA256 of `t + "." + raw body`) and returns the event.
 * Pass the raw request body exactly as received. The secret comes from BISEDD_WEBHOOK_SECRET unless given.
 * @param {string | Uint8Array} rawBody
 * @param {string | null | undefined} signatureHeader
 * @param {{ secret?: string, toleranceSeconds?: number, now?: number, env?: Record<string, string | undefined> }} [options]
 */
export function verifyWebhook(rawBody, signatureHeader, options = {}) {
  const secret = options.secret ?? (options.env ?? process.env).BISEDD_WEBHOOK_SECRET;
  if (!secret) throw new BiseddError("Set BISEDD_WEBHOOK_SECRET (whsec_…) in the server's environment", { type: "signature_verification_error" });
  const tolerance = options.toleranceSeconds ?? 300;
  const now = options.now ?? Math.floor(Date.now() / 1000);
  const fail = (m) => new BiseddError(m, { type: "signature_verification_error" });
  if (typeof signatureHeader !== "string") throw fail("Missing Bisedd-Signature");
  let t;
  const v1 = [];
  for (const part of signatureHeader.split(",")) {
    const [k, v] = part.trim().split("=", 2);
    if (k === "t") t = Number(v);
    if (k === "v1" && /^[0-9a-f]{64}$/i.test(v ?? "")) v1.push(Buffer.from(v, "hex"));
  }
  if (!Number.isInteger(t) || v1.length === 0) throw fail("Bad Bisedd-Signature");
  if (Math.abs(now - t) > tolerance) throw fail("Signature timestamp too far from now");
  const body = typeof rawBody === "string" ? Buffer.from(rawBody, "utf8") : Buffer.from(rawBody);
  const expected = createHmac("sha256", secret).update(`${t}.`).update(body).digest();
  if (!v1.some((s) => s.length === expected.length && timingSafeEqual(s, expected))) throw fail("Signature does not match");
  return JSON.parse(body.toString("utf8"));
}

export default Bisedd;
