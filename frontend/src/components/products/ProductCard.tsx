/**
 * بطاقة منتج — تعرض بيانات خادمية فقط. السعر الأدنى من متغيرات الخادم،
 * والتوفر من حقل available الخادمي. إضافة السلة بمتغير محدد من المستخدم.
 */
import { Link } from "react-router-dom";

import { useLocale } from "@/i18n";
import { formatMoney } from "@/i18n/format";
import type { Product } from "@/types/api";

export function lowestPrice(product: Product): string | null {
  let best: number | null = null;
  let bestRaw: string | null = null;
  for (const variant of product.variants) {
    const value = Number(variant.price);
    if (Number.isFinite(value) && (best === null || value < best)) {
      best = value;
      bestRaw = variant.price;
    }
  }
  return bestRaw;
}

export function totalAvailable(product: Product): number {
  return product.variants.reduce((sum, v) => sum + (v.available > 0 ? v.available : 0), 0);
}

export function ProductCard({ product }: { product: Product }) {
  const { t, locale } = useLocale();
  const price = lowestPrice(product);
  const inStock = totalAvailable(product) > 0;

  return (
    <article className="flex flex-col rounded-xl border border-slate-200 bg-surface p-4 shadow-sm transition hover:shadow-md">
      <Link to={`/products/${product.id}`} className="focus:outline-none focus-visible:ring-2 focus-visible:ring-brand rounded-lg">
        <h3 className="line-clamp-2 min-h-12 font-semibold text-ink">{product.name}</h3>
      </Link>
      {product.short_description ? (
        <p className="mt-1 line-clamp-2 text-sm text-muted">{product.short_description}</p>
      ) : null}
      <div className="mt-3 flex items-center justify-between gap-2">
        <span className="font-bold text-brand-dark" aria-label={t("common.price")}>
          {price ? formatMoney(price, locale) : "—"}
        </span>
        <span
          className={`rounded-full px-2 py-1 text-xs font-medium ${
            inStock ? "bg-green-100 text-success" : "bg-red-100 text-danger"
          }`}
        >
          {inStock ? t("products.inStock") : t("products.outOfStock")}
        </span>
      </div>
      <Link
        to={`/products/${product.id}`}
        className="mt-4 inline-flex min-h-11 items-center justify-center rounded-lg border border-brand px-4 py-2 font-medium text-brand-dark hover:bg-brand-light focus:outline-none focus-visible:ring-2 focus-visible:ring-brand"
      >
        {t("products.details")}
      </Link>
    </article>
  );
}
