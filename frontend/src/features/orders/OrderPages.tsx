/**
 * الطلبات: قائمة المالك فقط من الخادم + تفاصيل وتتبع شحن وسجل حالات
 * وإلغاء (للمعلق فقط خادميًا) وطلب استرداد. لا عرض لطلبات غير مملوكة أبدًا.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import type { FormEvent } from "react";
import { Link, useParams } from "react-router-dom";

import { Alert, EmptyState, ErrorState, LoadingState, StatusBadge } from "@/components/common/ui";
import { useLocale } from "@/i18n";
import { formatDateTime, formatMoney } from "@/i18n/format";
import { authService, notificationsService, ordersService, paymentsService, shippingService } from "@/services/api";
import { authContext, useSessionStore } from "@/store/session";
import type { Order } from "@/types/api";

function OrderSummaryCard({ order }: { order: Order }) {
  const { t, locale } = useLocale();
  return (
    <li className="rounded-xl border border-slate-200 bg-surface p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Link
          to={`/orders/${order.id}`}
          className="font-mono font-bold focus:outline-none focus-visible:ring-2 focus-visible:ring-brand rounded"
          dir="ltr"
        >
          {order.order_number}
        </Link>
        <StatusBadge status={order.status} />
      </div>
      <p className="mt-2 text-sm text-muted">
        {formatDateTime(order.placed_at, locale)} · {order.items.length} ×
      </p>
      <p className="mt-1 font-bold">
        {formatMoney(order.grand_total, locale, order.currency)}
      </p>
      <span className="sr-only">{t("orders.detail")}</span>
    </li>
  );
}

export function OrdersPage() {
  const { t } = useLocale();
  const token = useSessionStore((s) => s.accessToken);
  const ordersQuery = useQuery({
    queryKey: ["orders", token],
    queryFn: () => ordersService.mine(authContext()),
  });

  return (
    <section>
      <h1 className="text-2xl font-bold">{t("orders.title")}</h1>
      <div className="mt-5">
        {ordersQuery.isLoading ? (
          <LoadingState />
        ) : ordersQuery.isError ? (
          <ErrorState error={ordersQuery.error} onRetry={() => void ordersQuery.refetch()} />
        ) : (ordersQuery.data?.length ?? 0) === 0 ? (
          <EmptyState message={t("orders.empty")} />
        ) : (
          <ul className="grid gap-3 md:grid-cols-2">
            {ordersQuery.data?.map((order) => <OrderSummaryCard key={order.id} order={order} />)}
          </ul>
        )}
      </div>
    </section>
  );
}

export function OrderDetailPage() {
  const { t, locale } = useLocale();
  const params = useParams();
  const orderId = params.id ?? "";
  const queryClient = useQueryClient();
  const [refundAmount, setRefundAmount] = useState("");
  const [refundReason, setRefundReason] = useState("");
  const [refundMessage, setRefundMessage] = useState(false);

  const orderQuery = useQuery({
    queryKey: ["order", orderId],
    queryFn: () => ordersService.detail(authContext(), orderId),
    enabled: orderId.length > 0,
  });
  const historyQuery = useQuery({
    queryKey: ["order-history", orderId],
    queryFn: () => ordersService.history(authContext(), orderId),
    enabled: orderId.length > 0,
  });
  const shipmentQuery = useQuery({
    queryKey: ["shipment", orderId],
    queryFn: () => shippingService.mineForOrder(authContext(), orderId),
    enabled: orderId.length > 0,
  });
  const paymentsQuery = useQuery({
    queryKey: ["payments-mine"],
    queryFn: () => paymentsService.mine(authContext()),
  });

  const cancelMutation = useMutation({
    mutationFn: () => ordersService.cancel(authContext(), orderId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["order", orderId] });
      void queryClient.invalidateQueries({ queryKey: ["orders"] });
    },
  });
  const refundMutation = useMutation({
    mutationFn: (paymentId: string) => paymentsService.requestRefund(authContext(), paymentId, refundAmount, refundReason),
    onSuccess: () => {
      setRefundMessage(true);
      setRefundAmount("");
      setRefundReason("");
    },
  });

  if (orderQuery.isLoading) return <LoadingState />;
  if (orderQuery.isError) return <ErrorState error={orderQuery.error} onRetry={() => void orderQuery.refetch()} />;
  const order = orderQuery.data;
  if (!order) return <EmptyState message={t("orders.empty")} />;

  const orderPayment = paymentsQuery.data?.find((p) => p.order === order.id);

  function onRefundSubmit(event: FormEvent) {
    event.preventDefault();
    if (orderPayment && refundAmount) refundMutation.mutate(orderPayment.id);
  }

  return (
    <section>
      <p className="text-sm">
        <Link to="/account/orders" className="text-muted underline focus:outline-none focus-visible:ring-2 focus-visible:ring-brand rounded">
          {t("orders.title")}
        </Link>
      </p>
      <div className="mt-3 flex flex-wrap items-center gap-3">
        <h1 className="font-mono text-2xl font-bold" dir="ltr">{order.order_number}</h1>
        <StatusBadge status={order.status} />
      </div>

      {cancelMutation.isSuccess ? (
        <div className="mt-4"><Alert tone="success">{t("orders.cancelled")}</Alert></div>
      ) : null}
      {cancelMutation.isError ? (
        <div className="mt-4"><ErrorState error={cancelMutation.error} /></div>
      ) : null}

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-surface p-5">
          <h2 className="font-bold">{t("orders.detail")}</h2>
          <ul className="mt-3 space-y-2 text-sm">
            {order.items.map((item) => (
              <li key={item.id} className="flex justify-between gap-3">
                <span>{item.product_name_snapshot} × {item.quantity}</span>
                <span>{formatMoney(item.line_total, locale, order.currency)}</span>
              </li>
            ))}
          </ul>
          <dl className="mt-4 space-y-1 border-t border-slate-200 pt-3 text-sm">
            <div className="flex justify-between"><dt>{t("common.subtotal")}</dt><dd>{formatMoney(order.subtotal, locale, order.currency)}</dd></div>
            <div className="flex justify-between"><dt>{t("checkout.shippingQuote")}</dt><dd>{formatMoney(order.shipping_total, locale, order.currency)}</dd></div>
            <div className="flex justify-between font-bold"><dt>{t("common.total")}</dt><dd>{formatMoney(order.grand_total, locale, order.currency)}</dd></div>
          </dl>
          {order.status === "pending_payment" ? (
            <button
              type="button"
              disabled={cancelMutation.isPending}
              onClick={() => cancelMutation.mutate()}
              className="mt-4 min-h-11 rounded-lg border border-danger px-4 py-2 font-medium text-danger hover:bg-red-50 disabled:opacity-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-danger"
            >
              {t("orders.cancel")}
            </button>
          ) : null}
        </div>

        <div className="space-y-6">
          <div className="rounded-xl border border-slate-200 bg-surface p-5">
            <h2 className="font-bold">{t("orders.shipment")}</h2>
            {shipmentQuery.isLoading ? (
              <p className="mt-2 text-muted">{t("common.loading")}</p>
            ) : shipmentQuery.isError ? (
              <p className="mt-2 text-sm text-muted">{t("orders.noShipment")}</p>
            ) : shipmentQuery.data ? (
              <dl className="mt-2 space-y-1 text-sm">
                <div className="flex gap-2"><dt className="font-medium text-muted">{t("orders.shipment")}:</dt><dd><StatusBadge status={shipmentQuery.data.status} /></dd></div>
                {shipmentQuery.data.tracking_number ? (
                  <div className="flex gap-2"><dt className="font-medium text-muted">Tracking:</dt><dd dir="ltr">{shipmentQuery.data.tracking_number}</dd></div>
                ) : null}
                {shipmentQuery.data.carrier ? (
                  <div className="flex gap-2"><dt className="font-medium text-muted">Carrier:</dt><dd>{shipmentQuery.data.carrier}</dd></div>
                ) : null}
              </dl>
            ) : (
              <p className="mt-2 text-sm text-muted">{t("orders.noShipment")}</p>
            )}
          </div>

          <div className="rounded-xl border border-slate-200 bg-surface p-5">
            <h2 className="font-bold">{t("orders.history")}</h2>
            {historyQuery.isLoading ? (
              <p className="mt-2 text-muted">{t("common.loading")}</p>
            ) : historyQuery.isError ? (
              <div className="mt-2"><ErrorState error={historyQuery.error} onRetry={() => void historyQuery.refetch()} /></div>
            ) : (historyQuery.data?.length ?? 0) === 0 ? (
              <p className="mt-2 text-sm text-muted">{t("common.empty")}</p>
            ) : (
              <ol className="mt-2 space-y-2 text-sm">
                {historyQuery.data?.map((entry) => (
                  <li key={entry.id} className="flex flex-wrap items-center gap-2">
                    <StatusBadge status={entry.to_status} />
                    <span className="text-muted">{formatDateTime(entry.created_at, locale)}</span>
                    {entry.reason ? <span>{entry.reason}</span> : null}
                  </li>
                ))}
              </ol>
            )}
          </div>

          {orderPayment ? (
            <div className="rounded-xl border border-slate-200 bg-surface p-5">
              <h2 className="font-bold">{t("orders.refund")}</h2>
              <p className="mt-2 text-sm text-muted">
                {t("common.price")}: {formatMoney(orderPayment.amount, locale, orderPayment.currency)} ·{" "}
                <StatusBadge status={orderPayment.status} />
              </p>
              {refundMessage ? (
                <div className="mt-3"><Alert tone="success">{t("orders.refundSubmitted")}</Alert></div>
              ) : null}
              {refundMutation.isError ? (
                <div className="mt-3"><ErrorState error={refundMutation.error} /></div>
              ) : null}
              <form onSubmit={onRefundSubmit} className="mt-3 space-y-3">
                <label className="block text-sm font-medium">
                  {t("orders.refundAmount")}
                  <input
                    required
                    inputMode="decimal"
                    dir="ltr"
                    value={refundAmount}
                    onChange={(e) => setRefundAmount(e.target.value)}
                    className="mt-1 block w-full min-h-11 rounded-lg border border-slate-300 px-3 py-2 focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand-light"
                  />
                </label>
                <label className="block text-sm font-medium">
                  {t("orders.refundReason")}
                  <input
                    value={refundReason}
                    onChange={(e) => setRefundReason(e.target.value)}
                    className="mt-1 block w-full min-h-11 rounded-lg border border-slate-300 px-3 py-2 focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand-light"
                  />
                </label>
                <button
                  type="submit"
                  disabled={refundMutation.isPending || !refundAmount}
                  className="min-h-11 rounded-lg border border-brand px-4 py-2 font-medium text-brand-dark hover:bg-brand-light disabled:opacity-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand"
                >
                  {t("orders.refund")}
                </button>
              </form>
            </div>
          ) : null}
        </div>
      </div>
    </section>
  );
}

export function AccountPage() {
  const { t, locale } = useLocale();
  const user = useSessionStore((s) => s.user);
  const queryClient = useQueryClient();
  const ordersQuery = useQuery({ queryKey: ["orders", "account-dashboard"], queryFn: () => ordersService.mine(authContext()) });
  const addressesQuery = useQuery({ queryKey: ["addresses"], queryFn: () => authService.listAddresses(authContext()) });
  const notificationsQuery = useQuery({
    queryKey: ["notifications"],
    queryFn: () => notificationsService.mine(authContext()),
  });
  const markReadMutation = useMutation({
    mutationFn: (id: number) => notificationsService.markRead(authContext(), id),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["notifications"] }),
  });

  return (
    <section>
      <h1 className="text-2xl font-bold">{t("account.title")}</h1>
      {user ? (
        <div className="mt-5 space-y-6">
          <div className="rounded-2xl bg-gradient-to-br from-brand-dark to-slate-900 p-6 text-white shadow-xl shadow-brand/10">
            <p className="text-sm text-brand-light">{t("account.dashboard")}</p>
            <p className="mt-2 text-2xl font-black">{user.full_name || user.email}</p>
            <p className="mt-1 text-sm text-slate-300" dir="ltr">{user.email}</p>
            <div className="mt-5 flex flex-wrap gap-2">
              {user.roles.map((role) => <span key={role} className="rounded-full bg-white/10 px-3 py-1 text-xs font-bold" dir="ltr">{role}</span>)}
            </div>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"><p className="text-sm text-muted">{t("account.ordersCount")}</p><p className="mt-2 text-3xl font-black text-brand-dark">{ordersQuery.data?.length ?? 0}</p></div>
            <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"><p className="text-sm text-muted">{t("account.addressesCount")}</p><p className="mt-2 text-3xl font-black text-brand-dark">{addressesQuery.data?.length ?? 0}</p></div>
            <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"><p className="text-sm text-muted">{t("account.activeRoles")}</p><p className="mt-2 text-3xl font-black text-brand-dark">{user.roles.length}</p></div>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="font-bold">{t("account.quickActions")}</h2>
            <div className="mt-4 flex flex-wrap gap-3">
              <Link to="/products" className="inline-flex min-h-11 items-center rounded-xl bg-brand px-4 py-2 font-bold text-white hover:bg-brand-dark">{t("account.shopNow")}</Link>
              <Link to="/account/orders" className="inline-flex min-h-11 items-center rounded-xl border border-slate-300 px-4 py-2 font-bold text-ink hover:bg-slate-50">{t("orders.title")}</Link>
            </div>
          </div>
        </div>
      ) : null}

      <div className="mt-6 rounded-xl border border-slate-200 bg-surface p-5">
        <h2 className="font-bold">{t("account.notifications")}</h2>
        {notificationsQuery.isLoading ? (
          <p className="mt-2 text-muted">{t("common.loading")}</p>
        ) : notificationsQuery.isError ? (
          <div className="mt-2"><ErrorState error={notificationsQuery.error} onRetry={() => void notificationsQuery.refetch()} /></div>
        ) : (notificationsQuery.data?.length ?? 0) === 0 ? (
          <p className="mt-2 text-sm text-muted">{t("account.noNotifications")}</p>
        ) : (
          <ul className="mt-3 space-y-2">
            {notificationsQuery.data?.map((notification) => (
              <li key={notification.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 p-3">
                <div className="min-w-0 flex-1">
                  <p className="font-medium">{notification.subject}</p>
                  <p className="text-sm text-muted">{notification.body}</p>
                  <p className="mt-1 text-xs text-muted">
                    {formatDateTime(notification.created_at, locale)}
                    {notification.read_at ? ` · ✓` : ""}
                  </p>
                </div>
                {!notification.read_at ? (
                  <button
                    type="button"
                    disabled={markReadMutation.isPending}
                    onClick={() => markReadMutation.mutate(notification.id)}
                    className="min-h-11 rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium hover:bg-slate-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand"
                  >
                    {t("account.markRead")}
                  </button>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
