/**
 * تنسيق محلي عبر Intl (docs/11 §9).
 * القيم المالية تصل نصوص Decimal من الخادم وتُنسَّق للعرض فقط —
 * ممنوع استخدامها في أي حساب تجاري هنا.
 */
import type { Locale } from "@/types/api";

function intlLocale(locale: Locale): string {
  return locale === "ar" ? "ar-EG" : "en-US";
}

/** تنسيق مبلغ نصي من الخادم للعرض. عند قيمة غير صالحة يعرض النص كما هو. */
export function formatMoney(value: string, locale: Locale, currency = "EGP"): string {
  const amount = Number(value);
  if (!Number.isFinite(amount)) return value;
  return new Intl.NumberFormat(intlLocale(locale), {
    style: "currency",
    currency,
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(amount);
}

export function formatDateTime(iso: string, locale: Locale): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return new Intl.DateTimeFormat(intlLocale(locale), {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

export function formatNumber(value: number, locale: Locale): string {
  return new Intl.NumberFormat(intlLocale(locale)).format(value);
}
