/**
 * السلة: عرض وتعديل كمية خادمي فقط. الأسعار والمجاميع من الخادم دائمًا،
 * وتعديل الكمية يعيد التحقق خادميًا (توفر/سعر) قبل أي طلب لاحق.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";

import { Alert, EmptyState, ErrorState, LoadingState, PrimaryButton, SecondaryButton } from "@/components/common/ui";
import { useLocale } from "@/i18n";
import { formatMoney } from "@/i18n/format";
import { cartService } from "@/services/api";
import { authContext, useSessionStore } from "@/store/session";

export function CartPage() {
  const { t, locale } = useLocale();
  const queryClient = useQueryClient();
  const user = useSessionStore((s) => s.user);
  const token = useSessionStore((s) => s.accessToken);

  const cartQuery = useQuery({
    queryKey: ["cart", token ?? "guest"],
    queryFn: () => cartService.get(authContext()),
  });

  const setQuantityMutation = useMutation({
    mutationFn: ({ variantId, quantity }: { variantId: number; quantity: number }) =>
      cartService.setQuantity(authContext(), variantId, quantity),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["cart"] }),
  });

  if (cartQuery.isLoading) return <LoadingState />;
  if (cartQuery.isError) return <ErrorState error={cartQuery.error} onRetry={() => void cartQuery.refetch()} />;

  const cart = cartQuery.data;
  if (!cart || cart.items.length === 0) {
    return (
      <section>
        <h1 className="text-2xl font-bold">{t("cart.title")}</h1>
        <div className="mt-5"><EmptyState message={t("cart.empty")} /></div>
        <p className="mt-4">
          <Link to="/products" className="font-medium text-brand-dark underline focus:outline-none focus-visible:ring-2 focus-visible:ring-brand rounded">
            {t("home.browse")}
          </Link>
        </p>
      </section>
    );
  }

  return (
    <section>
      <h1 className="text-2xl font-bold">{t("cart.title")}</h1>
      {setQuantityMutation.isError ? (
        <div className="mt-4"><ErrorState error={setQuantityMutation.error} /></div>
      ) : null}
      {setQuantityMutation.isSuccess ? (
        <div className="mt-4"><Alert tone="success">{t("cart.updated")}</Alert></div>
      ) : null}

      <ul className="mt-6 space-y-3">
        {cart.items.map((item) => (
          <li key={item.id} className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-surface p-4">
            <div className="min-w-0 flex-1">
              <p className="font-semibold">{item.product_name}</p>
              <p className="text-sm text-muted" dir="ltr">{item.sku}</p>
              <p className="mt-1 text-sm text-muted">
                {formatMoney(item.unit_price, locale)} × {item.quantity} ={" "}
                <span className="font-bold text-ink">{formatMoney(item.line_total, locale)}</span>
              </p>
            </div>
            <label className="text-sm font-medium">
              <span className="sr-only">{t("common.quantity")}</span>
              <input
                type="number"
                min={0}
                max={99}
                defaultValue={item.quantity}
                aria-label={`${item.product_name} — ${t("common.quantity")}`}
                className="min-h-11 w-24 rounded-lg border border-slate-300 px-3 py-2 focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand-light"
                onBlur={(e) => {
                  const next = Number(e.target.value);
                  if (Number.isFinite(next) && next !== item.quantity) {
                    setQuantityMutation.mutate({ variantId: item.variant, quantity: next });
                  }
                }}
              />
            </label>
            <SecondaryButton
              disabled={setQuantityMutation.isPending}
              onClick={() => setQuantityMutation.mutate({ variantId: item.variant, quantity: 0 })}
            >
              {t("common.remove")}
            </SecondaryButton>
          </li>
        ))}
      </ul>

      <div className="mt-6 flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-surface p-4">
        <p className="text-lg">
          {t("common.subtotal")}: <strong>{formatMoney(cart.subtotal, locale)}</strong>
          <span className="ms-2 text-sm text-muted">({cart.items_count})</span>
        </p>
        {user ? (
          <Link
            to="/checkout"
            className="inline-flex min-h-11 items-center rounded-lg bg-brand px-5 py-2.5 font-medium text-white hover:bg-brand-dark focus:outline-none focus-visible:ring-2 focus-visible:ring-brand"
          >
            {t("cart.checkout")}
          </Link>
        ) : (
          <span className="flex items-center gap-3">
            <PrimaryButton onClick={() => { window.location.href = "/login"; }}>{t("cart.loginToCheckout")}</PrimaryButton>
          </span>
        )}
      </div>
    </section>
  );
}
