/**
 * مكونات مشتركة (docs/11 §3/§4/§13): حالات Loading/Empty/Error موحدة،
 * ممنوع شاشة فارغة صامتة عند خطأ. تباين AA ولمس ≥44px وإتاحة ARIA.
 */
import type { ReactNode } from "react";

import { useLocale } from "@/i18n";
import { ApiClientError } from "@/services/http";

export function errorMessageFor(err: unknown, t: (k: "common.timeout" | "common.offline" | "common.unauthorized" | "common.error") => string): string {
  if (err instanceof ApiClientError) {
    if (err.isTimeout) return t("common.timeout");
    if (err.isNetwork) return t("common.offline");
    if (err.isUnauthorized) return t("common.unauthorized");
    return err.message || t("common.error");
  }
  return t("common.error");
}

export function LoadingState({ label }: { label?: string }) {
  const { t } = useLocale();
  return (
    <div role="status" aria-live="polite" className="flex items-center gap-3 py-10 text-muted">
      <span
        aria-hidden="true"
        className="inline-block h-6 w-6 animate-spin rounded-full border-2 border-brand border-t-transparent"
      />
      <span>{label ?? t("common.loading")}</span>
    </div>
  );
}

export function SkeletonGrid({ count = 6 }: { count?: number }) {
  return (
    <div aria-hidden="true" className="grid grid-cols-2 gap-4 md:grid-cols-3 lg:grid-cols-4">
      {Array.from({ length: count }).map((_, i) => (
        <div key={i} className="h-44 animate-pulse rounded-xl bg-slate-200" />
      ))}
    </div>
  );
}

export function EmptyState({ message }: { message: string }) {
  return (
    <div role="status" className="rounded-xl border border-dashed border-slate-300 bg-surface p-8 text-center text-muted">
      {message}
    </div>
  );
}

export function ErrorState({
  error,
  onRetry,
}: {
  error: unknown;
  onRetry?: (() => void) | undefined;
}) {
  const { t } = useLocale();
  return (
    <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-6 text-danger">
      <p className="font-medium">{errorMessageFor(error, t)}</p>
      {onRetry ? (
        <button
          type="button"
          onClick={onRetry}
          className="mt-3 min-h-11 rounded-lg bg-danger px-4 py-2 font-medium text-white hover:bg-red-800 focus:outline-none focus-visible:ring-2 focus-visible:ring-danger"
        >
          {t("common.retry")}
        </button>
      ) : null}
    </div>
  );
}

export function Alert({ children, tone = "info" }: { children: ReactNode; tone?: "info" | "success" | "warning" | "error" }) {
  const tones: Record<string, string> = {
    info: "border-slate-200 bg-slate-50 text-ink",
    success: "border-green-200 bg-green-50 text-success",
    warning: "border-amber-200 bg-amber-50 text-warning",
    error: "border-red-200 bg-red-50 text-danger",
  };
  return (
    <div role="status" className={`rounded-lg border p-3 text-sm ${tones[tone]}`}>
      {children}
    </div>
  );
}

export function StatusBadge({ status }: { status: string }) {
  const { t } = useLocale();
  const known = [
    "pending_payment",
    "paid",
    "processing",
    "shipped",
    "delivered",
    "completed",
    "cancelled",
    "returned",
    "succeeded",
    "failed",
    "created",
    "pending",
  ] as const;
  const label = (known as readonly string[]).includes(status)
    ? t(`status.${status}` as Parameters<typeof t>[0])
    : status;
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-brand-light px-2.5 py-1 text-xs font-medium text-brand-dark">
      {label}
    </span>
  );
}

export function PrimaryButton({
  children,
  disabled,
  type = "button",
  onClick,
  className = "",
}: {
  children: ReactNode;
  disabled?: boolean;
  type?: "button" | "submit";
  onClick?: () => void;
  className?: string;
}) {
  return (
    <button
      type={type}
      disabled={disabled}
      onClick={onClick}
      className={`min-h-11 rounded-lg bg-brand px-5 py-2.5 font-medium text-white transition hover:bg-brand-dark disabled:cursor-not-allowed disabled:opacity-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand ${className}`}
    >
      {children}
    </button>
  );
}

export function SecondaryButton({
  children,
  disabled,
  type = "button",
  onClick,
}: {
  children: ReactNode;
  disabled?: boolean;
  type?: "button" | "submit";
  onClick?: () => void;
}) {
  return (
    <button
      type={type}
      disabled={disabled}
      onClick={onClick}
      className="min-h-11 rounded-lg border border-slate-300 bg-surface px-4 py-2 font-medium text-ink transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand"
    >
      {children}
    </button>
  );
}
