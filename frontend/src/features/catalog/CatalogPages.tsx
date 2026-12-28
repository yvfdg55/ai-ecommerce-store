/**
 * الكتالوج: قائمة بفلترة خادمية (q/category عبر API) + تفاصيل بمتغيرات
 * وتقييمات وتوصيات ذات صلة. لا فلترة محلية لبيانات كبيرة ولا أسعار محلية.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Alert, EmptyState, ErrorState, LoadingState, SkeletonGrid } from "@/components/common/ui";
import { ProductCard, lowestPrice } from "@/components/products/ProductCard";
import { useDebouncedValue } from "@/hooks/useDebouncedValue";
import { useLocale } from "@/i18n";
import { formatDateTime, formatMoney } from "@/i18n/format";
import { aiService, catalogService, cartService, reviewsService } from "@/services/api";
import { authContext, useSessionStore } from "@/store/session";
import type { Product, Review } from "@/types/api";

export function HomePage() {
  const { t } = useLocale();
  const categoriesQuery = useQuery({ queryKey: ["categories"], queryFn: () => catalogService.categories() });
  const productsQuery = useQuery({ queryKey: ["products", "home"], queryFn: () => catalogService.products() });
  const recommendationsQuery = useQuery({
    queryKey: ["recommendations", "home"],
    queryFn: () => aiService.recommendations(authContext()),
  });

  return (
    <div className="space-y-12">
      <section className="relative overflow-hidden rounded-[2rem] bg-gradient-to-br from-brand-dark via-slate-900 to-brand px-6 py-12 text-white shadow-2xl shadow-brand/10 md:px-10 md:py-16">
        <div aria-hidden="true" className="absolute -end-16 -top-20 h-64 w-64 rounded-full bg-brand-light/20 blur-3xl" />
        <div aria-hidden="true" className="absolute -bottom-24 start-1/3 h-64 w-64 rounded-full bg-cyan-300/10 blur-3xl" />
        <div className="relative max-w-3xl">
          <span className="inline-flex rounded-full border border-white/20 bg-white/10 px-3 py-1 text-xs font-bold text-brand-light">AI E-COMMERCE</span>
          <h1 className="mt-5 text-3xl font-black leading-tight md:text-5xl">{t("home.hero.title")}</h1>
          <p className="mt-4 max-w-2xl text-base leading-8 text-slate-200 md:text-lg">{t("home.hero.subtitle")}</p>
        </div>
        <Link
          to="/products"
          className="relative mt-8 inline-flex min-h-12 items-center rounded-xl bg-white px-6 py-3 font-bold text-brand-dark shadow-lg transition hover:-translate-y-0.5 hover:bg-brand-light focus:outline-none focus-visible:ring-2 focus-visible:ring-white"
        >
          {t("home.browse")}
        </Link>
      </section>

      <section aria-labelledby="home-categories">
        <h2 id="home-categories" className="text-xl font-bold">{t("home.categories")}</h2>
        {categoriesQuery.isLoading ? (
          <div className="mt-4"><LoadingState /></div>
        ) : categoriesQuery.isError ? (
          <div className="mt-4"><ErrorState error={categoriesQuery.error} onRetry={() => void categoriesQuery.refetch()} /></div>
        ) : (categoriesQuery.data?.length ?? 0) === 0 ? (
          <div className="mt-4"><EmptyState message={t("common.empty")} /></div>
        ) : (
          <ul className="mt-4 flex flex-wrap gap-2">
            {categoriesQuery.data?.map((category) => (
              <li key={category.id}>
                <Link
                  to={`/products?category=${category.id}`}
                  className="inline-flex min-h-11 items-center rounded-full border border-brand bg-surface px-4 py-2 font-medium text-brand-dark hover:bg-brand-light focus:outline-none focus-visible:ring-2 focus-visible:ring-brand"
                >
                  {category.name}
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section aria-labelledby="home-latest">
        <h2 id="home-latest" className="text-xl font-bold">{t("home.latest")}</h2>
        <div className="mt-4">
          {productsQuery.isLoading ? (
            <SkeletonGrid />
          ) : productsQuery.isError ? (
            <ErrorState error={productsQuery.error} onRetry={() => void productsQuery.refetch()} />
          ) : (productsQuery.data?.length ?? 0) === 0 ? (
            <EmptyState message={t("products.noResults")} />
          ) : (
            <div className="grid grid-cols-2 gap-4 md:grid-cols-3 lg:grid-cols-4">
              {productsQuery.data?.slice(0, 8).map((product) => <ProductCard key={product.id} product={product} />)}
            </div>
          )}
        </div>
      </section>

      <section aria-labelledby="home-recommended">
        <h2 id="home-recommended" className="text-xl font-bold">{t("home.recommended")}</h2>
        <div className="mt-4">
          {recommendationsQuery.isLoading ? (
            <LoadingState />
          ) : recommendationsQuery.isError ? (
            <ErrorState error={recommendationsQuery.error} onRetry={() => void recommendationsQuery.refetch()} />
          ) : (recommendationsQuery.data?.items.length ?? 0) === 0 ? (
            <EmptyState message={t("common.empty")} />
          ) : (
            <ul className="grid grid-cols-2 gap-4 md:grid-cols-3 lg:grid-cols-4">
              {recommendationsQuery.data?.items.map((item) => (
                <li key={item.product_id} className="rounded-xl border border-slate-200 bg-surface p-4">
                  <Link to={`/products/${item.product_id}`} className="font-semibold text-ink hover:text-brand-dark focus:outline-none focus-visible:ring-2 focus-visible:ring-brand rounded">
                    {item.name}
                  </Link>
                  <p className="mt-2 font-bold text-brand-dark">
                    {item.price ? formatMoney(item.price, "ar") : "—"}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>
    </div>
  );
}

export function ProductListPage() {
  const { t } = useLocale();
  const [searchParams, setSearchParams] = useSearchParams();
  const [text, setText] = useState(searchParams.get("q") ?? "");
  const categoryParam = searchParams.get("category");
  const category = categoryParam ? Number(categoryParam) : null;
  const debouncedText = useDebouncedValue(text, 300);

  const categoriesQuery = useQuery({ queryKey: ["categories"], queryFn: () => catalogService.categories() });
  const productsQuery = useQuery({
    queryKey: ["products", debouncedText, category],
    queryFn: () => catalogService.products({ q: debouncedText.trim() || undefined, category }),
  });

  function onCategoryChange(value: string) {
    const next = new URLSearchParams(searchParams);
    if (value) next.set("category", value);
    else next.delete("category");
    setSearchParams(next, { replace: true });
  }

  return (
    <section>
      <h1 className="text-2xl font-bold">{t("products.title")}</h1>
      <div className="mt-5 flex flex-col gap-3 sm:flex-row sm:items-end">
        <label className="block flex-1 text-sm font-medium">
          {t("products.searchPlaceholder")}
          <input
            value={text}
            onChange={(e) => setText(e.target.value)}
            className="mt-1 block w-full min-h-11 rounded-lg border border-slate-300 px-3 py-2 focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand-light"
          />
        </label>
        <label className="block text-sm font-medium sm:w-64">
          {t("products.allCategories")}
          <select
            value={categoryParam ?? ""}
            onChange={(e) => onCategoryChange(e.target.value)}
            className="mt-1 block w-full min-h-11 rounded-lg border border-slate-300 bg-surface px-3 py-2 focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand-light"
          >
            <option value="">{t("products.allCategories")}</option>
            {categoriesQuery.data?.map((c) => (
              <option key={c.id} value={c.id}>{c.name}</option>
            ))}
          </select>
        </label>
      </div>

      <div className="mt-6" aria-live="polite">
        {productsQuery.isLoading ? (
          <SkeletonGrid />
        ) : productsQuery.isError ? (
          <ErrorState error={productsQuery.error} onRetry={() => void productsQuery.refetch()} />
        ) : (productsQuery.data?.length ?? 0) === 0 ? (
          <EmptyState message={t("products.noResults")} />
        ) : (
          <div className="grid grid-cols-2 gap-4 md:grid-cols-3 lg:grid-cols-4">
            {productsQuery.data?.map((product) => <ProductCard key={product.id} product={product} />)}
          </div>
        )}
      </div>
    </section>
  );
}

const reviewSchema = z.object({
  rating: z.number().min(1).max(5),
  title: z.string().max(150).optional(),
  body: z.string().max(2000).optional(),
});
type ReviewValues = z.infer<typeof reviewSchema>;

function ReviewsSection({ product }: { product: Product }) {
  const { t, locale } = useLocale();
  const user = useSessionStore((s) => s.user);
  const queryClient = useQueryClient();
  const reviewsQuery = useQuery({
    queryKey: ["reviews", product.id],
    queryFn: () => reviewsService.forProduct(product.id),
  });
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<ReviewValues>({ resolver: zodResolver(reviewSchema), defaultValues: { rating: 5 } });

  const createMutation = useMutation({
    mutationFn: (values: ReviewValues) => reviewsService.create(authContext(), product.id, values),
    onSuccess: () => {
      reset({ rating: 5, title: "", body: "" });
      void queryClient.invalidateQueries({ queryKey: ["reviews", product.id] });
    },
  });

  return (
    <section aria-labelledby="product-reviews" className="mt-10">
      <h2 id="product-reviews" className="text-xl font-bold">{t("reviews.title")}</h2>
      {reviewsQuery.isLoading ? (
        <div className="mt-4"><LoadingState /></div>
      ) : reviewsQuery.isError ? (
        <div className="mt-4"><ErrorState error={reviewsQuery.error} onRetry={() => void reviewsQuery.refetch()} /></div>
      ) : reviewsQuery.data && reviewsQuery.data.count > 0 ? (
        <div className="mt-4 space-y-3">
          <p className="text-sm text-muted">
            <span className="text-warning" aria-label={`${t("reviews.rating")}: ${reviewsQuery.data.average}/5`}>
              {"★".repeat(Math.round(Number(reviewsQuery.data.average)))}{"☆".repeat(5 - Math.round(Number(reviewsQuery.data.average)))}
            </span>{" "}{reviewsQuery.data.average}/5 · {reviewsQuery.data.count}
          </p>
          <ul className="space-y-3">
            {reviewsQuery.data.results.map((review: Review) => (
              <li key={review.id} className="rounded-xl border border-slate-200 bg-surface p-4">
                <p className="font-medium">
                  {review.author_name}
                  {review.is_verified_purchase ? (
                    <span className="ms-2 rounded-full bg-green-100 px-2 py-0.5 text-xs text-success">{t("reviews.verified")}</span>
                  ) : null}
                </p>
                <p className="mt-1 text-sm text-warning" aria-label={`${t("reviews.rating")}: ${review.rating}/5`}>
                  {"★".repeat(review.rating)}{"☆".repeat(5 - review.rating)}
                </p>
                {review.title ? <p className="mt-1 font-medium">{review.title}</p> : null}
                {review.body ? <p className="mt-1 text-muted">{review.body}</p> : null}
                <p className="mt-2 text-xs text-muted">{formatDateTime(review.created_at, locale)}</p>
              </li>
            ))}
          </ul>
        </div>
      ) : (
        <div className="mt-4"><EmptyState message={t("reviews.none")} /></div>
      )}

      <div className="mt-6 rounded-xl border border-slate-200 bg-surface p-4">
        <h3 className="font-bold">{t("reviews.write")}</h3>
        {!user ? (
          <p className="mt-2 text-sm text-muted">
            {t("reviews.loginToWrite")}{" "}
            <Link to="/login" className="font-medium text-brand-dark underline">{t("nav.login")}</Link>
          </p>
        ) : (
          <form noValidate className="mt-3 space-y-3" onSubmit={(e) => { void handleSubmit((v) => createMutation.mutate(v))(e); }}>
            <label className="block text-sm font-medium">
              {t("reviews.rating")} *
              <select
                className="mt-1 block w-full min-h-11 rounded-lg border border-slate-300 px-3 py-2 focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand-light"
                {...register("rating", { valueAsNumber: true })}
              >
                {[5, 4, 3, 2, 1].map((n) => (
                  <option key={n} value={n}>{n} ★</option>
                ))}
              </select>
              {errors.rating ? <span role="alert" className="mt-1 block text-danger">{errors.rating.message}</span> : null}
            </label>
            <label className="block text-sm font-medium">
              {t("reviews.titleField")}
              <input className="mt-1 block w-full min-h-11 rounded-lg border border-slate-300 px-3 py-2 focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand-light" {...register("title")} />
            </label>
            <label className="block text-sm font-medium">
              {t("reviews.body")}
              <textarea rows={3} className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand-light" {...register("body")} />
            </label>
            {createMutation.isError ? <ErrorState error={createMutation.error} /> : null}
            {createMutation.isSuccess ? <Alert tone="success">{t("reviews.pendingNote")}</Alert> : null}
            <button
              type="submit"
              disabled={createMutation.isPending}
              className="min-h-11 rounded-lg bg-brand px-5 py-2.5 font-medium text-white hover:bg-brand-dark disabled:opacity-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand"
            >
              {t("reviews.submit")}
            </button>
          </form>
        )}
      </div>
    </section>
  );
}

export function ProductDetailPage() {
  const { t, locale } = useLocale();
  const params = useParams();
  const productId = Number(params.id);
  const queryClient = useQueryClient();
  const [selectedVariantId, setSelectedVariantId] = useState<number | null>(null);
  const [quantity, setQuantity] = useState(1);
  const [addedMessage, setAddedMessage] = useState(false);

  const productQuery = useQuery({
    queryKey: ["product", productId],
    queryFn: () => catalogService.product(productId),
    enabled: Number.isFinite(productId) && productId > 0,
  });
  const product: Product | undefined = productQuery.data;
  const relatedQuery = useQuery({
    queryKey: ["recommendations", productId],
    queryFn: () => aiService.recommendations(authContext(), productId, 4),
    enabled: Boolean(product),
  });

  const activeVariant = useMemo(() => {
    if (!product) return undefined;
    return product.variants.find((v) => v.id === selectedVariantId) ?? product.variants[0];
  }, [product, selectedVariantId]);

  const addMutation = useMutation({
    mutationFn: (variantId: number) => cartService.addItem(authContext(), variantId, quantity),
    onSuccess: () => {
      setAddedMessage(true);
      void queryClient.invalidateQueries({ queryKey: ["cart"] });
    },
  });

  if (productQuery.isLoading) return <LoadingState />;
  if (productQuery.isError) return <ErrorState error={productQuery.error} onRetry={() => void productQuery.refetch()} />;
  if (!product) return <EmptyState message={t("products.noResults")} />;

  const price = lowestPrice(product);

  return (
    <section>
      <nav aria-label={t("products.title")} className="text-sm text-muted">
        <Link to="/products" className="underline focus:outline-none focus-visible:ring-2 focus-visible:ring-brand rounded">{t("nav.products")}</Link>
        {product.category_name ? <span> / {product.category_name}</span> : null}
      </nav>
      <h1 className="mt-3 text-2xl font-bold">{product.name}</h1>
      {product.short_description ? <p className="mt-2 text-muted">{product.short_description}</p> : null}

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-surface p-6">
          <p className="text-3xl font-bold text-brand-dark">{price ? formatMoney(price, locale) : "—"}</p>
          {product.description ? <p className="mt-4 whitespace-pre-line text-ink">{product.description}</p> : null}
          {Object.keys(product.attributes).length > 0 ? (
            <dl className="mt-4 space-y-1 text-sm">
              {Object.entries(product.attributes).map(([key, value]) => (
                <div key={key} className="flex gap-2">
                  <dt className="font-medium text-muted">{key}:</dt>
                  <dd>{String(value)}</dd>
                </div>
              ))}
            </dl>
          ) : null}
        </div>

        <div className="rounded-2xl border border-slate-200 bg-surface p-6">
          <label className="block text-sm font-medium">
            {t("products.variant")}
            <select
              value={activeVariant?.id ?? ""}
              onChange={(e) => setSelectedVariantId(Number(e.target.value))}
              className="mt-1 block w-full min-h-11 rounded-lg border border-slate-300 px-3 py-2 focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand-light"
            >
              {product.variants.map((variant) => (
                <option key={variant.id} value={variant.id} disabled={variant.available <= 0}>
                  {variant.name || variant.sku} — {formatMoney(variant.price, locale)}
                  {variant.available <= 0 ? ` (${t("products.outOfStock")})` : ""}
                </option>
              ))}
            </select>
          </label>

          {activeVariant ? (
            <p className="mt-3 text-sm">
              <span className={activeVariant.available > 0 ? "text-success" : "text-danger"}>
                {activeVariant.available > 0 ? `${t("products.inStock")} (${activeVariant.available})` : t("products.outOfStock")}
              </span>
              <span className="ms-3 text-muted" dir="ltr">{activeVariant.sku}</span>
            </p>
          ) : null}

          <label className="mt-4 block text-sm font-medium">
            {t("common.quantity")}
            <input
              type="number"
              min={1}
              max={99}
              value={quantity}
              onChange={(e) => setQuantity(Math.max(1, Math.min(99, Number(e.target.value) || 1)))}
              className="mt-1 block w-full min-h-11 rounded-lg border border-slate-300 px-3 py-2 focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand-light"
            />
          </label>

          {addedMessage ? (
            <div className="mt-4"><Alert tone="success">{t("cart.updated")}</Alert></div>
          ) : null}
          {addMutation.isError ? (
            <div className="mt-4"><ErrorState error={addMutation.error} /></div>
          ) : null}

          <button
            type="button"
            disabled={!activeVariant || activeVariant.available <= 0 || addMutation.isPending}
            onClick={() => activeVariant && addMutation.mutate(activeVariant.id)}
            className="mt-5 min-h-11 w-full rounded-lg bg-brand px-5 py-2.5 font-medium text-white hover:bg-brand-dark disabled:cursor-not-allowed disabled:opacity-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand"
          >
            {t("products.addToCart")}
          </button>
          <p className="mt-3">
            <Link to="/cart" className="text-sm font-medium text-brand-dark underline focus:outline-none focus-visible:ring-2 focus-visible:ring-brand rounded">
              {t("nav.cart")}
            </Link>
          </p>
        </div>
      </div>

      <ReviewsSection product={product} />

      <section aria-labelledby="related-products" className="mt-10">
        <h2 id="related-products" className="text-xl font-bold">{t("products.related")}</h2>
        <div className="mt-4">
          {relatedQuery.isLoading ? (
            <LoadingState />
          ) : relatedQuery.isError ? (
            <ErrorState error={relatedQuery.error} onRetry={() => void relatedQuery.refetch()} />
          ) : (relatedQuery.data?.items.length ?? 0) === 0 ? (
            <EmptyState message={t("common.empty")} />
          ) : (
            <ul className="grid grid-cols-2 gap-4 md:grid-cols-4">
              {relatedQuery.data?.items.map((item) => (
                <li key={item.product_id} className="rounded-xl border border-slate-200 bg-surface p-4">
                  <Link to={`/products/${item.product_id}`} className="font-semibold focus:outline-none focus-visible:ring-2 focus-visible:ring-brand rounded">
                    {item.name}
                  </Link>
                  <p className="mt-2 font-bold text-brand-dark">{item.price ? formatMoney(item.price, locale) : "—"}</p>
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>
    </section>
  );
}
