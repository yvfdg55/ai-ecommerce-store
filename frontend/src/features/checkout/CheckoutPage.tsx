/**
 * إتمام الشراء (docs/11 §6 — Checkout):
 * - عنوان محفوظ أو جديد، مراجعة خادمية، ثم إنشاء طلب بمفتاح Idempotency ثابت
 *   لكل محاولة مستخدم (يُعاد استخدامه عند التكرار فلا يتكرر الطلب).
 * - الدفع: بدء فقط بمفتاح Idempotency؛ لا نجاح بصري قبل تأكيد الخادم.
 *   عند وجود checkout_url من المزود يُحوَّل المستخدم إليه، وإلا تُعرض الحالة.
 * - عروض شحن تقديرية عبر /shipping/quote/ قبل الطلب (لا تُحسب محليًا).
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";

import { AddressForm } from "@/components/forms/AddressForm";
import { Alert, EmptyState, ErrorState, LoadingState, PrimaryButton, SecondaryButton, StatusBadge } from "@/components/common/ui";
import { useLocale } from "@/i18n";
import { formatMoney } from "@/i18n/format";
import { authService, cartService, ordersService, paymentsService, shippingService } from "@/services/api";
import { newIdempotencyKey } from "@/services/http";
import { authContext, useSessionStore } from "@/store/session";
import type { AddressInput, Order, Payment } from "@/types/api";

export function CheckoutPage() {
  const { t, locale } = useLocale();
  const queryClient = useQueryClient();
  const user = useSessionStore((s) => s.user);
  const orderIdempotencyKey = useRef<string>(newIdempotencyKey());
  const paymentIdempotencyKey = useRef<string>(newIdempotencyKey());
  const [selectedAddressId, setSelectedAddressId] = useState<number | null>(null);
  const [createdOrder, setCreatedOrder] = useState<Order | null>(null);
  const [payment, setPayment] = useState<Payment | null>(null);

  const cartQuery = useQuery({ queryKey: ["cart", "checkout"], queryFn: () => cartService.get(authContext()) });
  const addressesQuery = useQuery({ queryKey: ["addresses"], queryFn: () => authService.listAddresses(authContext()) });

  const cart = cartQuery.data;
  const subtotal = cart?.subtotal ?? "0";

  const shippingQuery = useQuery({
    queryKey: ["shipping-quote", subtotal],
    queryFn: () => shippingService.quote({ subtotal, country: "EG" }),
    enabled: Boolean(cart && cart.items.length > 0 && !createdOrder),
  });

  const createAddressMutation = useMutation({
    mutationFn: (input: AddressInput) => authService.createAddress(authContext(), input),
    onSuccess: (address) => {
      setSelectedAddressId(address.id);
      void queryClient.invalidateQueries({ queryKey: ["addresses"] });
    },
  });

  const createOrderMutation = useMutation({
    mutationFn: (addressId: number) => ordersService.create(authContext(), addressId, orderIdempotencyKey.current),
    onSuccess: (order) => {
      setCreatedOrder(order);
      void queryClient.invalidateQueries({ queryKey: ["cart"] });
      void queryClient.invalidateQueries({ queryKey: ["orders"] });
    },
  });

  const initiatePaymentMutation = useMutation({
    mutationFn: (orderId: string) => paymentsService.initiate(authContext(), orderId, paymentIdempotencyKey.current),
    onSuccess: (result) => {
      setPayment(result);
      if (result.checkout_url) {
        // تحويل خارجي لرابط مزود الدفع كما أعاده الخادم — لا حالة محلية هنا
        window.location.assign(result.checkout_url);
      }
    },
  });

  const effectiveAddressId = useMemo(() => {
    if (selectedAddressId != null) return selectedAddressId;
    const addresses = addressesQuery.data ?? [];
    const fallback = addresses.find((a) => a.is_default) ?? addresses[0];
    return fallback?.id ?? null;
  }, [selectedAddressId, addressesQuery.data]);

  if (!user) {
    return (
      <section>
        <h1 className="text-2xl font-bold">{t("checkout.title")}</h1>
        <div className="mt-4"><Alert tone="warning">{t("cart.loginToCheckout")}</Alert></div>
        <p className="mt-3">
          <Link to="/login" state={{ from: "/checkout" }} className="font-medium text-brand-dark underline focus:outline-none focus-visible:ring-2 focus-visible:ring-brand rounded">
            {t("nav.login")}
          </Link>
        </p>
      </section>
    );
  }

  if (cartQuery.isLoading || addressesQuery.isLoading) return <LoadingState />;
  if (cartQuery.isError) return <ErrorState error={cartQuery.error} onRetry={() => void cartQuery.refetch()} />;
  if (addressesQuery.isError) return <ErrorState error={addressesQuery.error} onRetry={() => void addressesQuery.refetch()} />;

  if (createdOrder) {
    return (
      <section>
        <h1 className="text-2xl font-bold">{t("checkout.title")}</h1>
        <div className="mt-4 space-y-3">
          <Alert tone="success">{t("checkout.orderCreated")}</Alert>
          <Alert tone="info">{t("checkout.paymentNote")}</Alert>
        </div>
        <div className="mt-5 rounded-xl border border-slate-200 bg-surface p-5">
          <p className="flex flex-wrap items-center gap-2">
            <span className="font-mono font-bold" dir="ltr">{createdOrder.order_number}</span>
            <StatusBadge status={createdOrder.status} />
          </p>
          <p className="mt-2">{t("common.total")}: <strong>{formatMoney(createdOrder.grand_total, locale, createdOrder.currency)}</strong></p>
          <ul className="mt-3 space-y-1 text-sm text-muted">
            {createdOrder.items.map((item) => (
              <li key={item.id}>
                {item.product_name_snapshot} × {item.quantity} — {formatMoney(item.line_total, locale, createdOrder.currency)}
              </li>
            ))}
          </ul>
        </div>

        {payment ? (
          <div className="mt-4 rounded-xl border border-slate-200 bg-surface p-5" role="status">
            <p>{t("checkout.paymentStarted")}</p>
            <p className="mt-2 flex items-center gap-2">
              <StatusBadge status={payment.status} />
              <span dir="ltr" className="text-muted">{payment.provider}</span>
            </p>
            {payment.failure_reason ? <p className="mt-2 text-danger">{payment.failure_reason}</p> : null}
          </div>
        ) : null}

        {initiatePaymentMutation.isError ? (
          <div className="mt-4"><ErrorState error={initiatePaymentMutation.error} /></div>
        ) : null}

        <div className="mt-5 flex flex-wrap gap-3">
          {!payment ? (
            <PrimaryButton
              disabled={initiatePaymentMutation.isPending}
              onClick={() => initiatePaymentMutation.mutate(createdOrder.id)}
            >
              {t("checkout.payNow")}
            </PrimaryButton>
          ) : null}
          <Link
            to={`/orders/${createdOrder.id}`}
            className="inline-flex min-h-11 items-center rounded-lg border border-slate-300 bg-surface px-4 py-2 font-medium focus:outline-none focus-visible:ring-2 focus-visible:ring-brand"
          >
            {t("orders.detail")}
          </Link>
        </div>
      </section>
    );
  }

  if (!cart || cart.items.length === 0) {
    return (
      <section>
        <h1 className="text-2xl font-bold">{t("checkout.title")}</h1>
        <div className="mt-4"><EmptyState message={t("cart.empty")} /></div>
      </section>
    );
  }

  return (
    <section>
      <h1 className="text-2xl font-bold">{t("checkout.title")}</h1>

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <div className="space-y-6">
          <div className="rounded-xl border border-slate-200 bg-surface p-5">
            <h2 className="font-bold">{t("checkout.address")}</h2>
            {(addressesQuery.data?.length ?? 0) > 0 ? (
              <ul className="mt-3 space-y-2">
                {addressesQuery.data?.map((address) => (
                  <li key={address.id}>
                    <label className="flex cursor-pointer items-start gap-2 rounded-lg border border-slate-200 p-3 hover:border-brand">
                      <input
                        type="radio"
                        name="shipping-address"
                        className="mt-1 h-5 w-5 accent-teal-700"
                        checked={effectiveAddressId === address.id}
                        onChange={() => setSelectedAddressId(address.id)}
                      />
                      <span>
                        <strong>{address.recipient_name}</strong> — {address.city}، {address.street}
                        {address.building ? `، ${address.building}` : ""}
                        {address.apartment ? `، ${address.apartment}` : ""}
                        {address.is_default ? (
                          <span className="ms-2 rounded-full bg-brand-light px-2 py-0.5 text-xs text-brand-dark">{t("account.defaultAddress")}</span>
                        ) : null}
                      </span>
                    </label>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-2 text-sm text-muted">{t("orders.empty")}</p>
            )}
          </div>

          <div className="rounded-xl border border-slate-200 bg-surface p-5">
            <h2 className="font-bold">{t("checkout.newAddress")}</h2>
            <div className="mt-3">
              <AddressForm
                submitLabel={t("account.addAddress")}
                isSubmitting={createAddressMutation.isPending}
                onSubmit={async (values) => {
                  await createAddressMutation.mutateAsync(values);
                }}
              />
            </div>
            {createAddressMutation.isError ? (
              <div className="mt-3"><ErrorState error={createAddressMutation.error} /></div>
            ) : null}
          </div>
        </div>

        <div className="space-y-6">
          <div className="rounded-xl border border-slate-200 bg-surface p-5">
            <h2 className="font-bold">{t("checkout.review")}</h2>
            <ul className="mt-3 space-y-2 text-sm">
              {cart.items.map((item) => (
                <li key={item.id} className="flex justify-between gap-3">
                  <span>{item.product_name} × {item.quantity}</span>
                  <span>{formatMoney(item.line_total, locale)}</span>
                </li>
              ))}
            </ul>
            <p className="mt-3 border-t border-slate-200 pt-3 font-bold">
              {t("common.subtotal")}: {formatMoney(cart.subtotal, locale)}
            </p>
          </div>

          <div className="rounded-xl border border-slate-200 bg-surface p-5">
            <h2 className="font-bold">{t("checkout.shippingQuote")}</h2>
            {shippingQuery.isLoading ? (
              <p className="mt-2 text-muted">{t("common.loading")}</p>
            ) : shippingQuery.isError ? (
              <div className="mt-2"><ErrorState error={shippingQuery.error} onRetry={() => void shippingQuery.refetch()} /></div>
            ) : (shippingQuery.data?.length ?? 0) === 0 ? (
              <p className="mt-2 text-sm text-muted">{t("common.empty")}</p>
            ) : (
              <ul className="mt-2 space-y-1 text-sm">
                {shippingQuery.data?.map((quote) => (
                  <li key={quote.method_id} className="flex justify-between gap-3">
                    <span>{quote.name} ({quote.estimated_days_min}–{quote.estimated_days_max})</span>
                    <span>{quote.is_free ? "—" : formatMoney(quote.price, locale)}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>

          {createOrderMutation.isError ? (
            <ErrorState error={createOrderMutation.error} />
          ) : null}

          <div className="flex flex-wrap gap-3">
            <PrimaryButton
              disabled={effectiveAddressId == null || createOrderMutation.isPending}
              onClick={() => {
                if (effectiveAddressId != null) createOrderMutation.mutate(effectiveAddressId);
              }}
            >
              {t("checkout.placeOrder")}
            </PrimaryButton>
            <SecondaryButton onClick={() => { window.location.href = "/cart"; }}>{t("common.back")}</SecondaryButton>
          </div>
          <Alert tone="info">{t("checkout.paymentNote")}</Alert>
        </div>
      </div>
    </section>
  );
}
