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
    <article className="group flex flex-col overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-sm transition duration-200 hover:-translate-y-1 hover:border-brand/30 hover:shadow-xl">
      <Link to={`/products/${product.id}`} className="focus:outline-none focus-visible:ring-2 focus-visible:ring-brand">
        <div className="relative grid h-32 place-items-center bg-gradient-to-br from-brand-light via-white to-slate-100 text-4xl font-black text-brand/25 transition group-hover:from-brand group-hover:to-brand-dark group-hover:text-white/30">
          <span aria-hidden="true">{product.name.trim().charAt(0).toUpperCase()}</span>
          <span className={`absolute end-3 top-3 rounded-full px-2.5 py-1 text-[11px] font-bold ${inStock ? "bg-white/90 text-success" : "bg-red-100 text-danger"}`}>
            {inStock ? t("products.inStock") : t("products.outOfStock")}
          </span>
        </div>
        <div className="p-4 pb-0">
          <h3 className="line-clamp-2 min-h-12 font-semibold text-ink">{product.name}</h3>
        </div>
      </Link>
      {product.short_description ? (
        <p className="px-4 pt-1 text-sm leading-6 text-muted line-clamp-2">{product.short_description}</p>
      ) : null}
      <div className="mt-auto flex items-center justify-between gap-2 px-4 pt-4">
        <span className="text-lg font-black text-brand-dark" aria-label={t("common.price")}>
          {price ? formatMoney(price, locale) : "—"}
        </span>
      </div>
      <Link
        to={`/products/${product.id}`}
        className="mx-4 mb-4 mt-4 inline-flex min-h-11 items-center justify-center rounded-xl bg-slate-100 px-4 py-2 font-bold text-brand-dark transition hover:bg-brand-light focus:outline-none focus-visible:ring-2 focus-visible:ring-brand"
      >
        {t("products.details")}
      </Link>
    </article>
  );
}
