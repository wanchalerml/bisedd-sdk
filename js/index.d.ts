// Types for js/index.js, from openapi.json (Bisedd Pay API 2026-10-31). Amounts are integers in satang.
export declare const API_BASE: string;
export declare const VERSION: string;
export declare const OPERATIONS: Readonly<Record<OperationId, readonly ["GET" | "POST", string]>>;

export type OperationId =
  | "getHealth" | "getAccount" | "createCheckoutSession" | "listCheckoutSessions" | "getCheckoutSession"
  | "expireCheckoutSession" | "submitSessionSlip" | "listPayments" | "getPayment" | "createRefund" | "getRefund"
  | "verifySlip" | "listSlips" | "getSlip" | "createTestPayment";

export interface List<T> { object: "list"; data: T[]; has_more: boolean }
export interface ListParams { limit?: number; starting_after?: string }

export interface LineItem {
  price_data?: { currency?: "thb"; unit_amount?: number; product_data: { name: string } };
  quantity?: number;
  name?: string;
  amount?: number;
}
export interface CheckoutSessionCreate {
  line_items?: LineItem[];
  amount_total?: number;
  description?: string;
  client_reference_id?: string;
  customer_email?: string;
  customer_details?: { name?: string };
  metadata?: Record<string, string>;
  success_url?: string;
  cancel_url?: string;
  expires_in?: number;
  expires_at?: number;
  payment_method_types?: "promptpay"[];
  locale?: "th" | "en" | "zh-TW";
  customer_ref?: string;
  payer?: { tail?: string; bank?: string };
  [extra: string]: unknown;
}
export interface Document {
  type?: "tax_invoice_receipt" | "abbreviated_tax_invoice" | "receipt";
  number?: string;
  date?: string;
  pdf_url?: string;
}
export interface CheckoutSession {
  id: string;
  object: "checkout.session";
  livemode?: boolean;
  status: "open" | "complete" | "expired";
  payment_status: "unpaid" | "paid";
  currency?: "thb";
  amount_subtotal?: number;
  amount_total: number;
  amount_due?: number;
  client_reference_id?: string | null;
  customer_email?: string | null;
  metadata?: Record<string, string>;
  url?: string | null;
  help_url?: string;
  success_url?: string;
  cancel_url?: string;
  locale?: string | null;
  confirm_mode?: "normal" | "slip_only";
  collect_payer?: boolean;
  payment?: string | null;
  paid_at?: number | null;
  paid_late?: boolean;
  created?: number | null;
  expires_at?: number | null;
  [extra: string]: unknown;
}
export interface Payment {
  id: string;
  object: "payment";
  livemode?: boolean;
  amount_received: number;
  currency?: "thb";
  method?: "promptpay";
  status?: "succeeded" | "partially_refunded" | "refunded";
  paid_at?: number | null;
  late?: boolean;
  checkout_session?: string | null;
  client_reference_id?: string | null;
  metadata?: Record<string, string>;
  document?: Document | null;
  [extra: string]: unknown;
}
export interface RefundCreate { payment: string; amount?: number; reason?: string }
export interface Refund {
  id: string;
  object: "refund";
  livemode?: boolean;
  amount: number;
  currency?: "thb";
  payment: string;
  reason?: string | null;
  status?: "succeeded";
  refunded_at?: number | null;
  created?: number | null;
  credit_note?: Document | null;
  [extra: string]: unknown;
}
export interface SlipInput { payload?: string; image?: Blob; amount?: number }
export interface Slip {
  object: "slip";
  id: string;
  livemode?: boolean;
  verdict: "green" | "yellow" | "red" | "blue";
  reasons?: string[] | null;
  trans_ref?: string | null;
  amount?: number;
  currency?: "thb";
  transferred_at?: number | null;
  sender?: Record<string, unknown>;
  receiver?: Record<string, unknown>;
  tokens?: number;
  [extra: string]: unknown;
}
export interface Event {
  id: string;
  object: "event";
  type: "payment.succeeded" | "payment.expired" | "receipt.issued" | "receipt.voided" | "credit_note.issued" | "webhook.test" | (string & {});
  created?: number;
  livemode?: boolean;
  api_version?: string;
  data: { object: Record<string, unknown> };
}

export declare class BiseddError extends Error {
  status: number;
  type: string;
  code?: string;
  param?: string;
  raw?: unknown;
}

export interface BiseddOptions {
  baseUrl?: string;
  fetch?: typeof fetch;
  timeoutMs?: number;
  /** Where to read BISEDD_API_KEY (default process.env). */
  env?: Record<string, string | undefined>;
}

export declare class Bisedd {
  constructor(options?: BiseddOptions);
  readonly baseUrl: string;
  readonly livemode: boolean;
  getHealth(): Promise<{ ok?: boolean; db_ms?: number; version?: string }>;
  getAccount(): Promise<{ object: "account"; livemode?: boolean; confirm_source?: "email" | "slip_only"; receiver_name?: string | null }>;
  createCheckoutSession(params: CheckoutSessionCreate, options?: { idempotencyKey?: string }): Promise<CheckoutSession>;
  listCheckoutSessions(params?: ListParams): Promise<List<CheckoutSession>>;
  getCheckoutSession(id: string): Promise<CheckoutSession>;
  expireCheckoutSession(id: string): Promise<CheckoutSession>;
  submitSessionSlip(id: string, slip: SlipInput): Promise<{ object: "slip_result"; session?: string; status?: string }>;
  listPayments(params?: ListParams): Promise<List<Payment>>;
  getPayment(id: string): Promise<Payment>;
  createRefund(params: RefundCreate, options?: { idempotencyKey?: string }): Promise<Refund>;
  getRefund(id: string): Promise<Refund>;
  verifySlip(slip: SlipInput): Promise<Slip>;
  listSlips(params?: ListParams): Promise<List<Slip>>;
  getSlip(id: string): Promise<Slip>;
  createTestPayment(params: { checkout_session: string; amount?: number }): Promise<CheckoutSession>;
  paginate(listMethod: "listCheckoutSessions", params?: ListParams): AsyncGenerator<CheckoutSession>;
  paginate(listMethod: "listPayments", params?: ListParams): AsyncGenerator<Payment>;
  paginate(listMethod: "listSlips", params?: ListParams): AsyncGenerator<Slip>;
}

export declare function verifyWebhook(
  rawBody: string | Uint8Array,
  signatureHeader: string | null | undefined,
  options?: { secret?: string; toleranceSeconds?: number; now?: number; env?: Record<string, string | undefined> },
): Event;

export default Bisedd;
