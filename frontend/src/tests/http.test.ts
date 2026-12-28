import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiClientError, apiRequest, newIdempotencyKey } from "@/services/http";

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe("apiRequest — عميل HTTP المركزي", () => {
  it("يرسل Authorization وIdempotency-Key عند توفرهما", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(jsonResponse(200, { ok: true }));
    await apiRequest("/orders/", { method: "POST", body: {}, token: "tok-1", idempotencyKey: "idem-1" });
    const init = fetchSpy.mock.calls[0]?.[1] as RequestInit;
    const headers = init.headers as Record<string, string>;
    expect(headers["Authorization"]).toBe("Token tok-1");
    expect(headers["Idempotency-Key"]).toBe("idem-1");
    const calledUrl = fetchSpy.mock.calls[0]?.[0];
    expect(typeof calledUrl === "string" ? calledUrl : "").toContain("/api/v1/orders/");
  });

  it("يصنّف خطأ 401 كـ Unauthorized مع code الخادم", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(jsonResponse(401, { detail: "غير مصرح", code: "unauthorized" }));
    await expect(apiRequest("/accounts/me/")).rejects.toMatchObject({
      status: 401,
      code: "unauthorized",
      isUnauthorized: true,
    });
  });

  it("لا يعيد محاولة POST أبدًا حتى عند 500", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(jsonResponse(500, { detail: "خطأ" }));
    await expect(apiRequest("/orders/", { method: "POST", body: {} })).rejects.toBeInstanceOf(ApiClientError);
    expect(fetchSpy).toHaveBeenCalledTimes(1);
  });

  it("يعيد محاولة GET عند 500 ثم ينجح", async () => {
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(jsonResponse(500, { detail: "خطأ" }))
      .mockResolvedValueOnce(jsonResponse(200, { ok: true }));
    const result = await apiRequest<{ ok: boolean }>("/catalog/products/");
    expect(result.ok).toBe(true);
    expect(fetchSpy).toHaveBeenCalledTimes(2);
  });

  it("يولّد مفاتيح Idempotency مختلفة في كل مرة", () => {
    expect(newIdempotencyKey()).not.toBe(newIdempotencyKey());
  });
});
