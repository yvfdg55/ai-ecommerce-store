import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { LocaleProvider } from "@/i18n";
import { AssistantPage } from "@/features/ai-assistant/AssistantPage";
import { SearchPage } from "@/features/search/SearchPage";
import { ProductCard } from "@/components/products/ProductCard";
import { useSessionStore } from "@/store/session";
import type { Product } from "@/types/api";

function wrapper(node: ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <LocaleProvider>{node}</LocaleProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

const sampleProduct: Product = {
  id: 1,
  name: "سماعات اختبار",
  slug: "test-headphones",
  short_description: "وصف قصير",
  description: "",
  category: 1,
  category_name: "صوتيات",
  status: "active",
  is_featured: false,
  attributes: {},
  variants: [
    {
      id: 11,
      sku: "HP-001",
      name: "أسود",
      option_values: {},
      price: "499.00",
      compare_at_price: null,
      is_active: true,
      available: 3,
    },
  ],
  created_at: "2026-01-01T00:00:00Z",
};

afterEach(() => {
  vi.restoreAllMocks();
  useSessionStore.getState().clear();
});

describe("بطاقة المنتج", () => {
  it("تعرض السعر الخادمي وحالة التوفر ورابط التفاصيل", () => {
    wrapper(<ProductCard product={sampleProduct} />);
    expect(screen.getByText("سماعات اختبار")).toBeInTheDocument();
    expect(screen.getByText(/متوفر/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /التفاصيل/ })).toHaveAttribute("href", "/products/1");
  });

  it("تعرض نفد المخزون عند صفر متاح", () => {
    const out: Product = { ...sampleProduct, variants: [{ ...sampleProduct.variants[0]!, available: 0 }] };
    wrapper(<ProductCard product={out} />);
    expect(screen.getByText(/نفد المخزون/)).toBeInTheDocument();
  });
});

describe("البحث الذكي — سقوط آمن للتقليدي", () => {
  it("يعرض نتائج تقليدية مع إشعار عند فشل خدمة الذكاء", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = typeof input === "string" ? input : input instanceof URL ? input.href : "";
      if (url.includes("/ai/search/")) return Promise.resolve(jsonResponse(500, { detail: "AI down" }));
      if (url.includes("/catalog/products/")) return Promise.resolve(jsonResponse(200, [sampleProduct]));
      return Promise.resolve(jsonResponse(404, { detail: "not found" }));
    });
    wrapper(<SearchPage />);
    const input = screen.getByPlaceholderText(/سماعات بلوتوث/);
    await userEvent.type(input, "سماعات");
    await userEvent.click(screen.getByRole("button", { name: /بحث/ }));
    await waitFor(() => {
      expect(screen.getByText(/البحث الذكي غير متاح مؤقتًا/)).toBeInTheDocument();
    });
    expect(screen.getByText("سماعات اختبار")).toBeInTheDocument();
  });
});

describe("مساعد التسوق — شفافية المصادر", () => {
  it("يعرض شارة التحقق مع الإجابة المؤكدة ولا ينفّذ أي إجراء", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = typeof input === "string" ? input : input instanceof URL ? input.href : "";
      if (url.includes("/ai/assistant/")) {
        return Promise.resolve(jsonResponse(200, {
          answer: "وجدت سماعات بسعر 499 في المتجر.",
          grounded: true,
          source: "rag_grounded",
          task: "assistant",
          sources_count: 2,
        }));
      }
      return Promise.resolve(jsonResponse(404, { detail: "not found" }));
    });
    wrapper(<AssistantPage />);
    await userEvent.type(screen.getByPlaceholderText(/اكتب سؤالك/), "هل توجد سماعات؟");
    await userEvent.click(screen.getByRole("button", { name: /اسأل/ }));
    await waitFor(() => {
      expect(screen.getByText(/مؤكدة من المصادر/)).toBeInTheDocument();
    });
    expect(screen.getByText(/وجدت سماعات بسعر 499/)).toBeInTheDocument();
    // لا أزرار شراء/دفع من مخرجات النموذج
    expect(screen.queryByRole("button", { name: /شراء|ادفع|دفع الآن/ })).not.toBeInTheDocument();
  });

  it("يعرض شارة غير مؤكدة عند إجابة بلا مصادر", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      jsonResponse(200, {
        answer: "لا أعرف.",
        grounded: false,
        source: "validation_rejected",
        task: "assistant",
      }),
    );
    wrapper(<AssistantPage />);
    await userEvent.type(screen.getByPlaceholderText(/اكتب سؤالك/), "سؤال غامض");
    await userEvent.click(screen.getByRole("button", { name: /اسأل/ }));
    await waitFor(() => {
      expect(screen.getByText(/غير مؤكدة/)).toBeInTheDocument();
    });
  });
});
