import { describe, expect, it } from "vitest";

import { formatMoney } from "@/i18n/format";
import { useSessionStore } from "@/store/session";
import type { AuthPayload } from "@/types/api";

const payload: AuthPayload = {
  access_token: "access-1",
  refresh_token: "refresh-1",
  token_type: "Token",
  user: {
    id: 7,
    email: "client@example.com",
    full_name: "عميل اختبار",
    phone: "",
    is_active: true,
    date_joined: "2026-01-01T00:00:00Z",
    email_verified_at: null,
    roles: ["customer"],
  },
};

describe("مخزن الجلسة", () => {
  it("يحفظ التوكنات والمستخدم ويسترجعها", () => {
    useSessionStore.getState().setAuth(payload);
    expect(useSessionStore.getState().accessToken).toBe("access-1");
    expect(useSessionStore.getState().user?.email).toBe("client@example.com");
    const raw = sessionStorage.getItem("ai-store.session.v1");
    expect(raw).toContain("access-1");
  });

  it("يمسح كل شيء عند تسجيل الخروج", () => {
    useSessionStore.getState().setAuth(payload);
    useSessionStore.getState().clear();
    expect(useSessionStore.getState().accessToken).toBeNull();
    expect(useSessionStore.getState().user).toBeNull();
    expect(sessionStorage.getItem("ai-store.session.v1")).toBeNull();
  });
});

describe("تنسيق المبالغ", () => {
  it("ينسّق Decimal نصيًا بعملة محلية دون حساب تجاري", () => {
    const formatted = formatMoney("1234.50", "en");
    expect(formatted).toContain("1,234.50");
  });

  it("يعرض القيمة كما هي عند نص غير صالح بدل الانهيار", () => {
    expect(formatMoney("غير-رقم", "ar")).toBe("غير-رقم");
  });
});
