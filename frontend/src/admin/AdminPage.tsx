/**
 * لوحة الإدارة — تُحمَّل كسولة (Lazy) ولا تتسرب لحزمة المتجر العامة.
 * الواجهة تخفي الأقسام غير المسموحة بصريًا حسب roles الجلسة فقط؛
 * الخادم يقرر الصلاحية دائمًا (403 يظهر برسالة صريحة لكل قسم).
 * لا مسار هنا يعدّل سعرًا أو طلبًا أو مخزونًا عبر الذكاء — تسوية المخزون
 * اليدوية فقط للصلاحية الخادمية، ومسودات الذكاء بانتظار اعتماد بشري.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import type { FormEvent, ReactNode } from "react";

import { Alert, EmptyState, ErrorState, LoadingState, StatusBadge } from "@/components/common/ui";
import { useLocale } from "@/i18n";
import { formatDateTime, formatMoney } from "@/i18n/format";
import { adminService, aiService, authService, catalogService, marketingService } from "@/services/api";
import { ApiClientError } from "@/services/http";
import { authContext, useSessionStore } from "@/store/session";
import type { AiDraft } from "@/types/api";

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="rounded-xl border border-slate-200 bg-surface p-5">
      <h2 className="text-lg font-bold">{title}</h2>
      <div className="mt-3">{children}</div>
    </section>
  );
}

function ForbiddenOrError({ error, onRetry }: { error: unknown; onRetry: () => void }) {
  const { t } = useLocale();
  if (error instanceof ApiClientError && error.status === 403) {
    return <Alert tone="warning">{t("admin.forbidden")}</Alert>;
  }
  return <ErrorState error={error} onRetry={onRetry} />;
}

function HealthSection() {
  const { t } = useLocale();
  const healthQuery = useQuery({ queryKey: ["admin-health"], queryFn: () => adminService.detailedHealth() });
  const outboxQuery = useQuery({ queryKey: ["admin-outbox"], queryFn: () => adminService.outboxPending(authContext()) });
  const auditQuery = useQuery({ queryKey: ["admin-audit"], queryFn: () => adminService.auditLogs(authContext()) });

  return (
    <div className="space-y-6">
      <Section title={t("admin.health")}>
        {healthQuery.isLoading ? (
          <LoadingState />
        ) : healthQuery.isError ? (
          <ForbiddenOrError error={healthQuery.error} onRetry={() => void healthQuery.refetch()} />
        ) : healthQuery.data ? (
          <dl className="space-y-1 text-sm">
            <div className="flex gap-2"><dt className="font-medium text-muted">status:</dt><dd dir="ltr">{healthQuery.data.status}</dd></div>
            <div className="flex gap-2"><dt className="font-medium text-muted">database:</dt><dd dir="ltr">{String(healthQuery.data.checks.database)}</dd></div>
            <div className="flex gap-2"><dt className="font-medium text-muted">outbox_pending:</dt><dd dir="ltr">{healthQuery.data.checks.outbox_pending}</dd></div>
          </dl>
        ) : null}
      </Section>

      <Section title={t("admin.outbox")}>
        {outboxQuery.isLoading ? (
          <LoadingState />
        ) : outboxQuery.isError ? (
          <ForbiddenOrError error={outboxQuery.error} onRetry={() => void outboxQuery.refetch()} />
        ) : (outboxQuery.data?.length ?? 0) === 0 ? (
          <EmptyState message={t("common.empty")} />
        ) : (
          <ul className="space-y-2 text-sm">
            {outboxQuery.data?.map((item) => (
              <li key={item.id} className="rounded-lg border border-slate-200 p-3">
                <span dir="ltr">{item.event_type}</span> · <span dir="ltr">{item.aggregate}</span> · attempts={item.attempts}
              </li>
            ))}
          </ul>
        )}
      </Section>

      <Section title={t("admin.audit")}>
        {auditQuery.isLoading ? (
          <LoadingState />
        ) : auditQuery.isError ? (
          <ForbiddenOrError error={auditQuery.error} onRetry={() => void auditQuery.refetch()} />
        ) : (auditQuery.data?.length ?? 0) === 0 ? (
          <EmptyState message={t("common.empty")} />
        ) : (
          <ul className="space-y-2 text-sm">
            {auditQuery.data?.slice(0, 20).map((entry) => (
              <li key={entry.id} className="rounded-lg border border-slate-200 p-3">
                <span dir="ltr">{entry.action}</span> · <span dir="ltr">{entry.entity_type}:{entry.entity_id}</span>
                <span className="block text-xs text-muted">{formatDateTime(entry.created_at, "ar")}</span>
              </li>
            ))}
          </ul>
        )}
      </Section>
    </div>
  );
}

function SalesSection() {
  const { t, locale } = useLocale();
  const summaryQuery = useQuery({ queryKey: ["admin-sales"], queryFn: () => adminService.salesSummary(authContext(), 30) });
  const topQuery = useQuery({ queryKey: ["admin-top"], queryFn: () => adminService.topProducts(authContext()) });
  const forecastQuery = useQuery({ queryKey: ["admin-forecast"], queryFn: () => aiService.salesForecast(authContext(), 7) });

  return (
    <div className="space-y-6">
      <Section title={t("admin.sales")}>
        {summaryQuery.isLoading ? (
          <LoadingState />
        ) : summaryQuery.isError ? (
          <ForbiddenOrError error={summaryQuery.error} onRetry={() => void summaryQuery.refetch()} />
        ) : summaryQuery.data ? (
          <dl className="space-y-1 text-sm">
            <div className="flex gap-2"><dt className="font-medium text-muted">{t("common.total")}:</dt><dd>{formatMoney(summaryQuery.data.revenue, locale)}</dd></div>
            <div className="flex gap-2"><dt className="font-medium text-muted">{t("orders.title")}:</dt><dd>{summaryQuery.data.orders}</dd></div>
            <div className="flex gap-2"><dt className="font-medium text-muted">days:</dt><dd dir="ltr">{summaryQuery.data.days}</dd></div>
          </dl>
        ) : null}
      </Section>

      <Section title={t("admin.topProducts")}>
        {topQuery.isLoading ? (
          <LoadingState />
        ) : topQuery.isError ? (
          <ForbiddenOrError error={topQuery.error} onRetry={() => void topQuery.refetch()} />
        ) : (topQuery.data?.length ?? 0) === 0 ? (
          <EmptyState message={t("common.empty")} />
        ) : (
          <ul className="space-y-1 text-sm">
            {topQuery.data?.map((row) => (
              <li key={row.product_id} className="flex justify-between gap-3">
                <span>{row.name}</span>
                <span>{row.units} · {formatMoney(row.revenue, locale)}</span>
              </li>
            ))}
          </ul>
        )}
      </Section>

      <Section title={t("admin.forecastSales")}>
        {forecastQuery.isLoading ? (
          <LoadingState />
        ) : forecastQuery.isError ? (
          <ForbiddenOrError error={forecastQuery.error} onRetry={() => void forecastQuery.refetch()} />
        ) : forecastQuery.data ? (
          <div className="space-y-1 text-sm">
            <p>{t("common.total")}: <strong>{formatMoney(forecastQuery.data.expected_total, locale)}</strong></p>
            <p className="text-muted">{forecastQuery.data.note}</p>
          </div>
        ) : null}
      </Section>
    </div>
  );
}

function StockSection() {
  const { t } = useLocale();
  const queryClient = useQueryClient();
  const [variantId, setVariantId] = useState("");
  const [delta, setDelta] = useState("");
  const [reason, setReason] = useState("");

  const levelsQuery = useQuery({ queryKey: ["admin-stock"], queryFn: () => adminService.stockLevels(authContext()) });
  const forecastQuery = useQuery({ queryKey: ["admin-inv-forecast"], queryFn: () => aiService.inventoryForecast(authContext(), 14) });

  const adjustMutation = useMutation({
    mutationFn: () => adminService.adjustStock(authContext(), { variant_id: Number(variantId), delta: Number(delta), reason }),
    onSuccess: () => {
      setDelta("");
      setReason("");
      void queryClient.invalidateQueries({ queryKey: ["admin-stock"] });
    },
  });

  function onAdjust(event: FormEvent) {
    event.preventDefault();
    if (variantId && delta && reason) adjustMutation.mutate();
  }

  return (
    <div className="space-y-6">
      <Section title={t("admin.stock")}>
        {levelsQuery.isLoading ? (
          <LoadingState />
        ) : levelsQuery.isError ? (
          <ForbiddenOrError error={levelsQuery.error} onRetry={() => void levelsQuery.refetch()} />
        ) : (levelsQuery.data?.length ?? 0) === 0 ? (
          <EmptyState message={t("common.empty")} />
        ) : (
          <ul className="space-y-1 text-sm">
            {levelsQuery.data?.slice(0, 30).map((level) => (
              <li key={level.id} className="flex flex-wrap justify-between gap-2">
                <span dir="ltr">{level.sku}</span>
                <span>
                  {level.quantity_available} / {level.quantity_reserved}
                  {level.is_low_stock ? <span className="ms-2 rounded-full bg-amber-100 px-2 py-0.5 text-xs text-warning">⚠</span> : null}
                </span>
              </li>
            ))}
          </ul>
        )}
      </Section>

      <Section title={t("admin.forecastInventory")}>
        {forecastQuery.isLoading ? (
          <LoadingState />
        ) : forecastQuery.isError ? (
          <ForbiddenOrError error={forecastQuery.error} onRetry={() => void forecastQuery.refetch()} />
        ) : (forecastQuery.data?.items.length ?? 0) === 0 ? (
          <EmptyState message={t("common.empty")} />
        ) : (
          <ul className="space-y-1 text-sm">
            {forecastQuery.data?.items.slice(0, 20).map((item) => (
              <li key={item.variant_id} className="flex flex-wrap justify-between gap-2">
                <span dir="ltr">{item.sku}</span>
                <span>
                  {item.quantity_available} · {item.estimated_days_left ?? "—"} · +{item.suggested_reorder_qty}
                  {item.below_threshold ? <span className="ms-2 rounded-full bg-red-100 px-2 py-0.5 text-xs text-danger">⚠</span> : null}
                </span>
              </li>
            ))}
          </ul>
        )}
      </Section>

      <Section title={t("admin.adjust")}>
        <form onSubmit={onAdjust} className="grid gap-3 sm:grid-cols-3">
          <label className="text-sm font-medium">
            Variant ID
            <input required dir="ltr" value={variantId} onChange={(e) => setVariantId(e.target.value)} className="mt-1 block w-full min-h-11 rounded-lg border border-slate-300 px-3 py-2 focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand-light" />
          </label>
          <label className="text-sm font-medium">
            {t("admin.delta")}
            <input required dir="ltr" value={delta} onChange={(e) => setDelta(e.target.value)} className="mt-1 block w-full min-h-11 rounded-lg border border-slate-300 px-3 py-2 focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand-light" />
          </label>
          <label className="text-sm font-medium">
            {t("admin.reason")}
            <input required value={reason} onChange={(e) => setReason(e.target.value)} className="mt-1 block w-full min-h-11 rounded-lg border border-slate-300 px-3 py-2 focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand-light" />
          </label>
          <div className="sm:col-span-3">
            <button type="submit" disabled={adjustMutation.isPending} className="min-h-11 rounded-lg bg-brand px-5 py-2.5 font-medium text-white hover:bg-brand-dark disabled:opacity-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand">
              {t("admin.adjust")}
            </button>
          </div>
        </form>
        {adjustMutation.isError ? (
          <div className="mt-3"><ForbiddenOrError error={adjustMutation.error} onRetry={() => adjustMutation.reset()} /></div>
        ) : null}
        {adjustMutation.isSuccess ? (
          <div className="mt-3"><Alert tone="success">{t("cart.updated")}</Alert></div>
        ) : null}
      </Section>
    </div>
  );
}

function AiGovernanceSection() {
  const { t } = useLocale();
  const queryClient = useQueryClient();
  const decisionsQuery = useQuery({ queryKey: ["admin-decisions"], queryFn: () => aiService.decisions(authContext()) });
  const draftsQuery = useQuery({ queryKey: ["admin-drafts"], queryFn: () => aiService.drafts(authContext()) });
  const switchesQuery = useQuery({ queryKey: ["admin-kill-switches"], queryFn: () => aiService.killSwitches(authContext()) });
  const [fraudUserId, setFraudUserId] = useState("");
  const [rfmUserId, setRfmUserId] = useState("");

  const reviewMutation = useMutation({
    mutationFn: ({ draft, approve }: { draft: AiDraft; approve: boolean }) =>
      aiService.reviewDraft(authContext(), draft.id, approve),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["admin-drafts"] }),
  });
  const switchMutation = useMutation({
    mutationFn: ({ taskType, enabled }: { taskType: string; enabled: boolean }) =>
      aiService.updateKillSwitch(authContext(), { task_type: taskType, is_enabled: enabled, reason: "لوحة الإدارة" }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["admin-kill-switches"] }),
  });

  const fraudQuery = useQuery({
    queryKey: ["admin-fraud", fraudUserId],
    queryFn: () => aiService.fraudSignal(authContext(), Number(fraudUserId)),
    enabled: fraudUserId.length > 0,
  });
  const rfmQuery = useQuery({
    queryKey: ["admin-rfm", rfmUserId],
    queryFn: () => aiService.customerRfm(authContext(), Number(rfmUserId)),
    enabled: rfmUserId.length > 0,
  });

  return (
    <div className="space-y-6">
      <Section title={t("admin.decisions")}>
        {decisionsQuery.isLoading ? (
          <LoadingState />
        ) : decisionsQuery.isError ? (
          <ForbiddenOrError error={decisionsQuery.error} onRetry={() => void decisionsQuery.refetch()} />
        ) : (decisionsQuery.data?.length ?? 0) === 0 ? (
          <EmptyState message={t("common.empty")} />
        ) : (
          <ul className="space-y-2 text-sm">
            {decisionsQuery.data?.slice(0, 20).map((row) => (
              <li key={row.id} className="rounded-lg border border-slate-200 p-3">
                <span dir="ltr">{row.task_type}</span> · <span dir="ltr">risk={row.risk_level}</span> ·{" "}
                <StatusBadge status={row.status} />
                <span className="block text-xs text-muted">{formatDateTime(row.created_at, "ar")}</span>
              </li>
            ))}
          </ul>
        )}
      </Section>

      <Section title={t("admin.drafts")}>
        {draftsQuery.isLoading ? (
          <LoadingState />
        ) : draftsQuery.isError ? (
          <ForbiddenOrError error={draftsQuery.error} onRetry={() => void draftsQuery.refetch()} />
        ) : (draftsQuery.data?.length ?? 0) === 0 ? (
          <EmptyState message={t("common.empty")} />
        ) : (
          <ul className="space-y-3 text-sm">
            {draftsQuery.data?.map((draft) => (
              <li key={draft.id} className="rounded-lg border border-slate-200 p-3">
                <p className="font-medium" dir="ltr">{draft.draft_type}</p>
                <p className="mt-1 whitespace-pre-line">{draft.content}</p>
                <p className="mt-2 flex flex-wrap items-center gap-2">
                  <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${draft.is_approved ? "bg-green-100 text-success" : "bg-amber-100 text-warning"}`}>
                    {draft.is_approved ? t("admin.approve") : "⏳"}
                  </span>
                  {!draft.is_approved ? (
                    <>
                      <button type="button" disabled={reviewMutation.isPending} onClick={() => reviewMutation.mutate({ draft, approve: true })} className="min-h-11 rounded-lg bg-brand px-4 py-2 font-medium text-white hover:bg-brand-dark disabled:opacity-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand">
                        {t("admin.approve")}
                      </button>
                      <button type="button" disabled={reviewMutation.isPending} onClick={() => reviewMutation.mutate({ draft, approve: false })} className="min-h-11 rounded-lg border border-danger px-4 py-2 font-medium text-danger hover:bg-red-50 disabled:opacity-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-danger">
                        {t("admin.reject")}
                      </button>
                    </>
                  ) : null}
                </p>
              </li>
            ))}
          </ul>
        )}
        {reviewMutation.isError ? (
          <div className="mt-3"><ForbiddenOrError error={reviewMutation.error} onRetry={() => reviewMutation.reset()} /></div>
        ) : null}
      </Section>

      <Section title={t("admin.killSwitches")}>
        {switchesQuery.isLoading ? (
          <LoadingState />
        ) : switchesQuery.isError ? (
          <ForbiddenOrError error={switchesQuery.error} onRetry={() => void switchesQuery.refetch()} />
        ) : (switchesQuery.data?.length ?? 0) === 0 ? (
          <EmptyState message={t("common.empty")} />
        ) : (
          <ul className="space-y-2 text-sm">
            {switchesQuery.data?.map((sw) => (
              <li key={sw.task_type} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 p-3">
                <span dir="ltr">{sw.task_type}: {String(sw.is_enabled)}</span>
                <button
                  type="button"
                  disabled={switchMutation.isPending}
                  onClick={() => switchMutation.mutate({ taskType: sw.task_type, enabled: !sw.is_enabled })}
                  className="min-h-11 rounded-lg border border-slate-300 px-4 py-2 font-medium hover:bg-slate-50 disabled:opacity-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand"
                >
                  {sw.is_enabled ? t("admin.disable") : t("admin.enable")}
                </button>
              </li>
            ))}
          </ul>
        )}
      </Section>

      <Section title={t("admin.fraud")}>
        <form
          onSubmit={(e) => { e.preventDefault(); void fraudQuery.refetch(); }}
          className="flex flex-wrap items-end gap-2"
        >
          <label className="text-sm font-medium">
            {t("admin.userId")}
            <input dir="ltr" value={fraudUserId} onChange={(e) => setFraudUserId(e.target.value)} className="mt-1 block min-h-11 w-40 rounded-lg border border-slate-300 px-3 py-2 focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand-light" />
          </label>
          <button type="submit" className="min-h-11 rounded-lg bg-brand px-4 py-2 font-medium text-white hover:bg-brand-dark focus:outline-none focus-visible:ring-2 focus-visible:ring-brand">
            {t("admin.check")}
          </button>
        </form>
        {fraudQuery.isError ? (
          <div className="mt-3"><ForbiddenOrError error={fraudQuery.error} onRetry={() => void fraudQuery.refetch()} /></div>
        ) : fraudQuery.data ? (
          <p className="mt-3 text-sm">
            score=<span dir="ltr">{fraudQuery.data.score}</span> · level=<span dir="ltr">{fraudQuery.data.level}</span> · {fraudQuery.data.note}
          </p>
        ) : null}
      </Section>

      <Section title={t("admin.rfm")}>
        <form
          onSubmit={(e) => { e.preventDefault(); void rfmQuery.refetch(); }}
          className="flex flex-wrap items-end gap-2"
        >
          <label className="text-sm font-medium">
            {t("admin.userId")}
            <input dir="ltr" value={rfmUserId} onChange={(e) => setRfmUserId(e.target.value)} className="mt-1 block min-h-11 w-40 rounded-lg border border-slate-300 px-3 py-2 focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand-light" />
          </label>
          <button type="submit" className="min-h-11 rounded-lg bg-brand px-4 py-2 font-medium text-white hover:bg-brand-dark focus:outline-none focus-visible:ring-2 focus-visible:ring-brand">
            {t("admin.check")}
          </button>
        </form>
        {rfmQuery.isError ? (
          <div className="mt-3"><ForbiddenOrError error={rfmQuery.error} onRetry={() => void rfmQuery.refetch()} /></div>
        ) : rfmQuery.data ? (
          <p className="mt-3 text-sm">
            segment=<span dir="ltr">{rfmQuery.data.segment}</span> · orders={rfmQuery.data.order_count} · spent={rfmQuery.data.total_spent}
          </p>
        ) : null}
      </Section>
    </div>
  );
}

function SystemSection() {
  const { t } = useLocale();
  const queryClient = useQueryClient();
  const usersQuery = useQuery({ queryKey: ["admin-users"], queryFn: () => authService.adminUsers(authContext()) });
  const rolesQuery = useQuery({ queryKey: ["admin-roles"], queryFn: () => authService.adminRoles(authContext()) });
  const [selectedRole, setSelectedRole] = useState<Record<number, string>>({});
  const roleMutation = useMutation({
    mutationFn: ({ userId, roleCode, action }: { userId: number; roleCode: string; action: "assign" | "revoke" }) =>
      action === "assign"
        ? authService.assignRole(authContext(), userId, roleCode)
        : authService.revokeRole(authContext(), userId, roleCode),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["admin-users"] }),
  });

  if (usersQuery.isLoading || rolesQuery.isLoading) return <LoadingState />;
  if (usersQuery.isError) return <ForbiddenOrError error={usersQuery.error} onRetry={() => void usersQuery.refetch()} />;
  if (rolesQuery.isError) return <ForbiddenOrError error={rolesQuery.error} onRetry={() => void rolesQuery.refetch()} />;

  const roles = rolesQuery.data?.filter((role) => role.is_active) ?? [];
  return (
    <div className="space-y-6">
      <Section title={t("admin.users")}>
        <div className="space-y-3">
          {usersQuery.data?.map((account) => {
            const chosen = selectedRole[account.id] ?? roles[0]?.code ?? "";
            return (
              <div key={account.id} className="rounded-xl border border-slate-200 p-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <p className="font-bold">{account.full_name || account.email}</p>
                    <p className="text-sm text-muted" dir="ltr">{account.email} · ID {account.id}</p>
                  </div>
                  <span className={`rounded-full px-2.5 py-1 text-xs font-bold ${account.is_active ? "bg-green-100 text-success" : "bg-red-100 text-danger"}`}>
                    {account.is_active ? t("admin.active") : t("admin.inactive")}
                  </span>
                </div>
                <div className="mt-3 flex flex-wrap gap-2">
                  {account.roles.map((role) => (
                    <span key={role} className="inline-flex items-center gap-2 rounded-full bg-slate-100 px-3 py-1 text-xs font-medium" dir="ltr">
                      {role}
                      <button type="button" disabled={roleMutation.isPending} onClick={() => roleMutation.mutate({ userId: account.id, roleCode: role, action: "revoke" })} className="font-bold text-danger hover:underline" aria-label={`${t("admin.revokeRole")} ${role}`}>×</button>
                    </span>
                  ))}
                </div>
                <div className="mt-4 flex flex-wrap items-end gap-2">
                  <label className="text-sm font-medium">
                    {t("admin.roles")}
                    <select value={chosen} onChange={(event) => setSelectedRole((current) => ({ ...current, [account.id]: event.target.value }))} className="mt-1 block min-h-11 rounded-lg border border-slate-300 bg-white px-3 py-2" dir="ltr">
                      {roles.map((role) => <option key={role.code} value={role.code}>{role.code}</option>)}
                    </select>
                  </label>
                  <button type="button" disabled={roleMutation.isPending || !chosen} onClick={() => roleMutation.mutate({ userId: account.id, roleCode: chosen, action: "assign" })} className="min-h-11 rounded-lg bg-brand px-4 py-2 font-bold text-white hover:bg-brand-dark disabled:opacity-50">{t("admin.assignRole")}</button>
                </div>
              </div>
            );
          })}
        </div>
        {roleMutation.isError ? <div className="mt-3"><ForbiddenOrError error={roleMutation.error} onRetry={() => roleMutation.reset()} /></div> : null}
      </Section>
    </div>
  );
}

function ProductManagerSection() {
  const { t } = useLocale();
  const client = useQueryClient();
  const products = useQuery({ queryKey: ["admin-products"], queryFn: () => catalogService.adminProducts(authContext()) });
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [status, setStatus] = useState("draft");
  const [editingId, setEditingId] = useState<number | null>(null);
  const create = useMutation({ mutationFn: () => catalogService.createProduct(authContext(), { name, slug, status: "draft" }), onSuccess: () => { setName(""); setSlug(""); void client.invalidateQueries({ queryKey: ["admin-products"] }); } });
  const update = useMutation({ mutationFn: () => catalogService.updateProduct(authContext(), editingId as number, { name, slug, status }), onSuccess: () => { setEditingId(null); setName(""); setSlug(""); setStatus("draft"); void client.invalidateQueries({ queryKey: ["admin-products"] }); } });
  const remove = useMutation({ mutationFn: (id: number) => catalogService.deleteProduct(authContext(), id), onSuccess: () => void client.invalidateQueries({ queryKey: ["admin-products"] }) });
  const beginEdit = (product: { id: number; name: string; slug: string; status: string }) => { setEditingId(product.id); setName(product.name); setSlug(product.slug); setStatus(product.status); };
  return <div className="space-y-6">
    <Section title={t("admin.products")}>
      {products.isLoading ? <LoadingState /> : products.isError ? <ForbiddenOrError error={products.error} onRetry={() => void products.refetch()} /> : <div className="grid gap-3 sm:grid-cols-2">{products.data?.map((product) => <div key={product.id} className="rounded-xl border border-slate-200 p-4"><p className="font-bold">{product.name}</p><p className="mt-1 text-xs text-muted" dir="ltr">#{product.id} · {product.status}</p><p className="mt-2 text-sm text-muted">{product.variants.length} variants</p><div className="mt-4 flex flex-wrap gap-2"><button type="button" onClick={() => beginEdit(product)} className="min-h-10 rounded-lg border border-slate-300 px-3 py-1.5 font-medium">{t("admin.edit")}</button><button type="button" disabled={remove.isPending} onClick={() => { if (window.confirm(t("admin.confirmDelete"))) remove.mutate(product.id); }} className="min-h-10 rounded-lg border border-red-300 px-3 py-1.5 font-medium text-danger disabled:opacity-50">{t("admin.delete")}</button></div></div>)}{products.data?.length === 0 ? <EmptyState message={t("common.empty")} /> : null}</div>}
    </Section>
    <Section title={editingId == null ? t("admin.createProduct") : t("admin.editProduct")}>
      <form className="grid gap-3 sm:grid-cols-4" onSubmit={(event) => { event.preventDefault(); if (editingId == null) { create.mutate(); } else { update.mutate(); } }}><input required value={name} onChange={(event) => setName(event.target.value)} placeholder={t("admin.productName")} className="min-h-11 rounded-lg border border-slate-300 px-3 py-2" /><input value={slug} onChange={(event) => setSlug(event.target.value)} placeholder={t("admin.productSlug")} dir="ltr" className="min-h-11 rounded-lg border border-slate-300 px-3 py-2" />{editingId != null ? <select value={status} onChange={(event) => setStatus(event.target.value)} className="min-h-11 rounded-lg border border-slate-300 bg-white px-3 py-2" dir="ltr"><option value="draft">draft</option><option value="active">active</option><option value="archived">archived</option></select> : null}<button type="submit" disabled={create.isPending || update.isPending} className="min-h-11 rounded-lg bg-brand px-4 py-2 font-bold text-white disabled:opacity-50">{editingId == null ? t("admin.createProduct") : t("admin.save")}</button>{editingId != null ? <button type="button" onClick={() => { setEditingId(null); setName(""); setSlug(""); setStatus("draft"); }} className="min-h-11 rounded-lg border border-slate-300 px-4 py-2 font-bold">{t("admin.cancel")}</button> : null}</form>
      {create.isError || update.isError || remove.isError ? <div className="mt-3"><ErrorState error={create.error || update.error || remove.error} /></div> : null}
    </Section>
  </div>;
}

function MarketingSection() {
  const { t } = useLocale();
  const client = useQueryClient();
  const coupons = useQuery({ queryKey: ["admin-coupons"], queryFn: () => marketingService.coupons(authContext()) });
  const campaigns = useQuery({ queryKey: ["admin-campaigns"], queryFn: () => marketingService.campaigns(authContext()) });
  const [code, setCode] = useState("");
  const [discount, setDiscount] = useState("");
  const [campaignName, setCampaignName] = useState("");
  const [editingCampaignId, setEditingCampaignId] = useState<number | null>(null);
  const couponCreate = useMutation({ mutationFn: () => marketingService.createCoupon(authContext(), { code, discount_type: "percentage", discount_value: discount, is_active: true }), onSuccess: () => { setCode(""); setDiscount(""); void client.invalidateQueries({ queryKey: ["admin-coupons"] }); } });
  const campaignCreate = useMutation({ mutationFn: () => marketingService.createCampaign(authContext(), { name: campaignName, channel: "email", subject: campaignName, body: campaignName, status: "draft" }), onSuccess: () => { setCampaignName(""); void client.invalidateQueries({ queryKey: ["admin-campaigns"] }); } });
  const campaignUpdate = useMutation({ mutationFn: () => marketingService.updateCampaign(authContext(), editingCampaignId as number, { name: campaignName }), onSuccess: () => { setEditingCampaignId(null); setCampaignName(""); void client.invalidateQueries({ queryKey: ["admin-campaigns"] }); } });
  const campaignRemove = useMutation({ mutationFn: (id: number) => marketingService.deleteCampaign(authContext(), id), onSuccess: () => void client.invalidateQueries({ queryKey: ["admin-campaigns"] }) });
  return <div className="grid gap-6 lg:grid-cols-2">
    <Section title={t("admin.coupons")}><ul className="space-y-2">{coupons.data?.map((coupon) => <li key={coupon.id} className="flex justify-between rounded-lg border border-slate-200 p-3"><span dir="ltr" className="font-bold">{coupon.code}</span><span>{coupon.discount_value} · {coupon.is_active ? t("admin.active") : t("admin.inactive")}</span></li>)}</ul><form className="mt-4 space-y-3" onSubmit={(event) => { event.preventDefault(); couponCreate.mutate(); }}><input required value={code} onChange={(event) => setCode(event.target.value.toUpperCase())} placeholder={t("admin.couponCode")} dir="ltr" className="min-h-11 w-full rounded-lg border border-slate-300 px-3 py-2" /><input required value={discount} onChange={(event) => setDiscount(event.target.value)} placeholder={t("admin.discountValue")} dir="ltr" className="min-h-11 w-full rounded-lg border border-slate-300 px-3 py-2" /><button type="submit" disabled={couponCreate.isPending} className="min-h-11 rounded-lg bg-brand px-4 py-2 font-bold text-white disabled:opacity-50">{t("admin.createCoupon")}</button></form></Section>
    <Section title={t("admin.campaigns")}><ul className="space-y-2">{campaigns.data?.map((campaign) => <li key={campaign.id} className="rounded-lg border border-slate-200 p-3"><p className="font-bold">{campaign.name}</p><p className="text-sm text-muted" dir="ltr">{campaign.channel} · {campaign.status}</p><div className="mt-3 flex gap-2"><button type="button" onClick={() => { setEditingCampaignId(campaign.id); setCampaignName(campaign.name); }} className="min-h-10 rounded-lg border border-slate-300 px-3 py-1.5 font-medium">{t("admin.edit")}</button><button type="button" disabled={campaignRemove.isPending} onClick={() => { if (window.confirm(t("admin.confirmDelete"))) campaignRemove.mutate(campaign.id); }} className="min-h-10 rounded-lg border border-red-300 px-3 py-1.5 font-medium text-danger disabled:opacity-50">{t("admin.delete")}</button></div></li>)}</ul><form className="mt-4 space-y-3" onSubmit={(event) => { event.preventDefault(); if (editingCampaignId == null) { campaignCreate.mutate(); } else { campaignUpdate.mutate(); } }}><input required value={campaignName} onChange={(event) => setCampaignName(event.target.value)} placeholder={t("admin.campaignName")} className="min-h-11 w-full rounded-lg border border-slate-300 px-3 py-2" /><div className="flex gap-2"><button type="submit" disabled={campaignCreate.isPending || campaignUpdate.isPending} className="min-h-11 rounded-lg bg-brand px-4 py-2 font-bold text-white disabled:opacity-50">{editingCampaignId == null ? t("admin.createCampaign") : t("admin.save")}</button>{editingCampaignId != null ? <button type="button" onClick={() => { setEditingCampaignId(null); setCampaignName(""); }} className="min-h-11 rounded-lg border border-slate-300 px-4 py-2 font-bold">{t("admin.cancel")}</button> : null}</div></form>{campaignCreate.isError || campaignUpdate.isError || campaignRemove.isError ? <div className="mt-3"><ErrorState error={campaignCreate.error || campaignUpdate.error || campaignRemove.error} /></div> : null}</Section>
  </div>;
}

const ADMIN_TABS = [
  { id: "health", roles: ["administrator", "finance_manager"] },
  { id: "sales", roles: ["finance_manager", "administrator"] },
  { id: "stock", roles: ["inventory_manager", "administrator", "finance_manager"] },
  { id: "ai", roles: ["administrator", "finance_manager", "product_manager", "support_agent"] },
  { id: "system", roles: ["administrator"] },
  { id: "products", roles: ["product_manager", "administrator"] },
  { id: "marketing", roles: ["marketing_manager", "administrator"] },
] as const;

type AdminTabId = (typeof ADMIN_TABS)[number]["id"];

export function AdminPage() {
  const { t } = useLocale();
  const user = useSessionStore((s) => s.user);
  const roles = user?.roles ?? [];
  const visibleTabs = ADMIN_TABS.filter((tab) => tab.roles.some((role) => roles.includes(role)));
  const [activeTab, setActiveTab] = useState<AdminTabId>("health");

  return (
    <section>
      <h1 className="text-2xl font-bold">{t("admin.title")}</h1>
      <p className="mt-2 text-muted">{t("admin.note")}</p>

      {visibleTabs.length === 0 ? (
        <div className="mt-5"><Alert tone="warning">{t("admin.forbidden")}</Alert></div>
      ) : (
        <>
          <div role="tablist" aria-label={t("admin.title")} className="mt-5 flex flex-wrap gap-2">
            {visibleTabs.map((tab) => (
              <button
                key={tab.id}
                role="tab"
                aria-selected={activeTab === tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                className={`min-h-11 rounded-lg px-4 py-2 font-medium focus:outline-none focus-visible:ring-2 focus-visible:ring-brand ${
                  activeTab === tab.id ? "bg-brand text-white" : "border border-slate-300 bg-surface hover:bg-slate-50"
                }`}
              >
              {tab.id === "health" ? t("admin.health") : tab.id === "sales" ? t("admin.sales") : tab.id === "stock" ? t("admin.stock") : tab.id === "ai" ? t("admin.decisions") : tab.id === "system" ? t("admin.system") : tab.id === "products" ? t("admin.products") : t("admin.marketing")}
              </button>
            ))}
          </div>
          <div className="mt-5">
            {activeTab === "health" ? <HealthSection /> : null}
            {activeTab === "sales" ? <SalesSection /> : null}
            {activeTab === "stock" ? <StockSection /> : null}
            {activeTab === "ai" ? <AiGovernanceSection /> : null}
            {activeTab === "system" ? <SystemSection /> : null}
            {activeTab === "products" ? <ProductManagerSection /> : null}
            {activeTab === "marketing" ? <MarketingSection /> : null}
          </div>
        </>
      )}
    </section>
  );
}
