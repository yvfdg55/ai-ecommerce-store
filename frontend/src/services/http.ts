/**
 * عميل HTTP مركزي (docs/11 §8):
 * - عنوان API من VITE_API_BASE_URL فقط — لا أسرار في الواجهة أبدًا.
 * - مهلة صارمة (AbortController) + تصنيف أخطاء موحّد.
 * - إعادة محاولة محدودة للطلبات الآمنة فقط (GET) مع تراجع أُسّي + Jitter.
 * - لا إعادة إرسال لعمليات حساسة (طلب/دفع) — مفاتيح Idempotency تُمرَّر صراحة.
 */
import type { ApiErrorBody } from "@/types/api";

const API_BASE: string = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "http://localhost:8000";
export const API_V1 = `${API_BASE.replace(/\/+$/, "")}/api/v1`;

const DEFAULT_TIMEOUT_MS = 15_000;
const MAX_GET_RETRIES = 2;

export class ApiClientError extends Error {
  readonly status: number;
  readonly code: string;
  readonly body: ApiErrorBody | null;
  readonly isTimeout: boolean;
  readonly isNetwork: boolean;

  constructor(opts: {
    message: string;
    status: number;
    code?: string;
    body?: ApiErrorBody | null;
    isTimeout?: boolean;
    isNetwork?: boolean;
  }) {
    super(opts.message);
    this.name = "ApiClientError";
    this.status = opts.status;
    this.code = opts.code ?? "";
    this.body = opts.body ?? null;
    this.isTimeout = opts.isTimeout ?? false;
    this.isNetwork = opts.isNetwork ?? false;
  }

  get isUnauthorized(): boolean {
    return this.status === 401;
  }
}

export interface RequestOptions {
  method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
  body?: unknown;
  token?: string | null;
  /** مفتاح Idempotency للعمليات الحساسة (طلب/دفع) — يُرسل كما هو للخادم */
  idempotencyKey?: string;
  timeoutMs?: number;
  /** هل الطلب آمن قابل لإعادة المحاولة؟ GET فقط افتراضيًا */
  retryable?: boolean;
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function backoff(attempt: number): number {
  // تراجع أُسّي 300ms→600ms مع Jitter حتى ±25% (لا Retry عاصف)
  const base = 300 * 2 ** attempt;
  return base + Math.round(base * (Math.random() * 0.5 - 0.25));
}

async function parseBody(response: Response): Promise<unknown> {
  const text = await response.text();
  if (!text) return null;
  try {
    return JSON.parse(text) as unknown;
  } catch {
    return { detail: text };
  }
}

function toErrorBody(value: unknown): ApiErrorBody | null {
  if (value !== null && typeof value === "object") return value as ApiErrorBody;
  return null;
}

async function attemptOnce(path: string, options: RequestOptions): Promise<unknown> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), options.timeoutMs ?? DEFAULT_TIMEOUT_MS);
  const headers: Record<string, string> = { Accept: "application/json" };
  if (options.body !== undefined) headers["Content-Type"] = "application/json";
  if (options.token) headers["Authorization"] = `Token ${options.token}`;
  if (options.idempotencyKey) headers["Idempotency-Key"] = options.idempotencyKey;

  let response: Response;
  const init: RequestInit = {
    method: options.method ?? "GET",
    headers,
    signal: controller.signal,
    credentials: "include",
  };
  if (options.body !== undefined) init.body = JSON.stringify(options.body);
  try {
    response = await fetch(`${API_V1}${path}`, init);
  } catch (err) {
    const timedOut = err instanceof DOMException && err.name === "AbortError";
    throw new ApiClientError({
      message: timedOut ? "انتهت مهلة الاتصال بالخادم" : "تعذّر الاتصال بالخادم",
      status: 0,
      code: timedOut ? "timeout" : "network_error",
      isTimeout: timedOut,
      isNetwork: !timedOut,
    });
  } finally {
    clearTimeout(timer);
  }

  const payload = await parseBody(response);
  if (!response.ok) {
    const body = toErrorBody(payload);
    throw new ApiClientError({
      message: body?.detail ?? `خطأ من الخادم (${response.status})`,
      status: response.status,
      code: body?.code ?? "",
      body,
    });
  }
  return payload;
}

/**
 * تنفيذ طلب API. يعيد البيانات المُحلَّلة أو يرمي ApiClientError مصنّفًا.
 * GET يُعاد محاولته مرتين كحد أقصى عند أخطاء الشبكة/المهلة/5xx؛
 * العمليات الكتابية لا تُعاد أبدًا تلقائيًا.
 */
export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const method = options.method ?? "GET";
  const retryable = options.retryable ?? method === "GET";
  const maxAttempts = retryable ? MAX_GET_RETRIES + 1 : 1;
  let lastError: unknown = null;

  for (let attempt = 0; attempt < maxAttempts; attempt += 1) {
    try {
      return (await attemptOnce(path, options)) as T;
    } catch (err) {
      lastError = err;
      const retryableError =
        err instanceof ApiClientError &&
        (err.isTimeout || err.isNetwork || (err.status >= 500 && err.status < 600));
      if (!retryable || !retryableError || attempt === maxAttempts - 1) throw err;
      await sleep(backoff(attempt));
    }
  }
  throw lastError instanceof Error ? lastError : new Error("خطأ غير معروف");
}

/** مفتاح Idempotency جديد لكل عملية حساسة — يُولَّد مرة ويُعاد استخدامه عند إعادة إرسال المستخدم نفسه */
export function newIdempotencyKey(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) return crypto.randomUUID();
  return `idem-${Date.now()}-${Math.random().toString(36).slice(2, 12)}`;
}
