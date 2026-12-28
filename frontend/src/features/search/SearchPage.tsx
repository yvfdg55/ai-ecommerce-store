/**
 * البحث الذكي (مستوى 0): عند فشل/تعطل خدمة الذكاء تسقط الواجهة فورًا
 * للبحث التقليدي بنفس الصفحة مع إشعار صريح — لا صفحة فارغة أبدًا (docs/11 §16).
 */
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import type { FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { Alert, EmptyState, ErrorState, LoadingState } from "@/components/common/ui";
import { ProductCard } from "@/components/products/ProductCard";
import { useLocale } from "@/i18n";
import { formatMoney } from "@/i18n/format";
import { aiService, catalogService } from "@/services/api";
import { authContext } from "@/store/session";

export function SearchPage() {
  const { t, locale } = useLocale();
  const [searchParams, setSearchParams] = useSearchParams();
  const initial = searchParams.get("q") ?? "";
  const [text, setText] = useState(initial);
  const [submitted, setSubmitted] = useState(initial);

  const smartQuery = useQuery({
    queryKey: ["ai-search", submitted],
    queryFn: () => aiService.search(authContext(), submitted, 12),
    enabled: submitted.trim().length > 0,
    retry: false,
  });
  const classicQuery = useQuery({
    queryKey: ["products", "classic", submitted],
    queryFn: () => catalogService.products({ q: submitted }),
    enabled: submitted.trim().length > 0,
  });

  const smartFailed = smartQuery.isError;

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    const value = text.trim();
    setSubmitted(value);
    if (value) setSearchParams({ q: value }, { replace: true });
    else setSearchParams({}, { replace: true });
  }

  return (
    <section>
      <h1 className="text-2xl font-bold">{t("search.title")}</h1>
      <form onSubmit={onSubmit} role="search" className="mt-5 flex gap-2">
        <label className="sr-only" htmlFor="smart-search">{t("search.placeholder")}</label>
        <input
          id="smart-search"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={t("search.placeholder")}
          className="min-h-11 flex-1 rounded-lg border border-slate-300 px-3 py-2 focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand-light"
        />
        <button
          type="submit"
          className="min-h-11 rounded-lg bg-brand px-5 py-2.5 font-medium text-white hover:bg-brand-dark focus:outline-none focus-visible:ring-2 focus-visible:ring-brand"
        >
          {t("search.submit")}
        </button>
      </form>

      <div className="mt-6" aria-live="polite">
        {!submitted.trim() ? (
          <EmptyState message={t("products.noResults")} />
        ) : smartQuery.isLoading || classicQuery.isLoading ? (
          <LoadingState />
        ) : smartFailed ? (
          <>
            <Alert tone="warning">{t("search.fallbackNote")}</Alert>
            <div className="mt-4">
              {classicQuery.isError ? (
                <ErrorState error={classicQuery.error} onRetry={() => void classicQuery.refetch()} />
              ) : (classicQuery.data?.length ?? 0) === 0 ? (
                <EmptyState message={t("products.noResults")} />
              ) : (
                <div className="grid grid-cols-2 gap-4 md:grid-cols-3 lg:grid-cols-4">
                  {classicQuery.data?.map((product) => <ProductCard key={product.id} product={product} />)}
                </div>
              )}
            </div>
          </>
        ) : (
          <>
            {smartQuery.data ? (
              <p className="mb-4 text-sm text-muted">
                {t("search.source")}: <span dir="ltr">{smartQuery.data.source}</span>
                {smartQuery.data.expanded_terms.length > 0 ? (
                  <> · {smartQuery.data.expanded_terms.join("، ")}</>
                ) : null}
              </p>
            ) : null}
            {(smartQuery.data?.items.length ?? 0) === 0 ? (
              <EmptyState message={t("products.noResults")} />
            ) : (
              <ul className="grid grid-cols-2 gap-4 md:grid-cols-3 lg:grid-cols-4">
                {smartQuery.data?.items.map((item) => (
                  <li key={item.product_id} className="rounded-xl border border-slate-200 bg-surface p-4">
                    <Link to={`/products/${item.product_id}`} className="font-semibold focus:outline-none focus-visible:ring-2 focus-visible:ring-brand rounded">
                      {item.name}
                    </Link>
                    <p className="mt-2 font-bold text-brand-dark">
                      {item.price ? formatMoney(item.price, locale) : "—"}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </>
        )}
      </div>
    </section>
  );
}
