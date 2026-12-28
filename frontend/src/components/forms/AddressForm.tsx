/**
 * نموذج عنوان (RHF + Zod) — تحقق شكلي أولي فقط؛ التحقق الخادمي ملزم دائمًا.
 * يُعاد استخدامه في Checkout وحساب العميل.
 */
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { useLocale } from "@/i18n";
import type { AddressInput } from "@/types/api";

const addressSchema = z.object({
  label: z.string().max(64).optional(),
  recipient_name: z.string().min(1).max(150),
  phone: z.string().max(32).optional(),
  country: z.string().min(1).max(2),
  city: z.string().min(1).max(120),
  area: z.string().max(120).optional(),
  street: z.string().min(1).max(255),
  building: z.string().max(64).optional(),
  apartment: z.string().max(64).optional(),
  notes: z.string().max(500).optional(),
  is_default: z.boolean().optional(),
});

export type AddressFormValues = z.infer<typeof addressSchema>;

const inputClass =
  "mt-1 block w-full min-h-11 rounded-lg border border-slate-300 px-3 py-2 text-ink focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand-light";

export function AddressForm({
  onSubmit,
  submitLabel,
  isSubmitting,
}: {
  onSubmit: (values: AddressInput) => void | Promise<void>;
  submitLabel: string;
  isSubmitting?: boolean;
}) {
  const { t } = useLocale();
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<AddressFormValues>({
    resolver: zodResolver(addressSchema),
    defaultValues: { country: "EG" },
  });

  return (
    <form
      noValidate
      className="grid grid-cols-1 gap-4 sm:grid-cols-2"
      onSubmit={(e) => { void handleSubmit(async (values) => { await onSubmit(values); })(e); }}
    >
      <label className="block text-sm font-medium text-ink">
        {t("address.recipient")} *
        <input className={inputClass} {...register("recipient_name")} aria-invalid={!!errors.recipient_name} />
        {errors.recipient_name ? <span role="alert" className="mt-1 block text-sm text-danger">{errors.recipient_name.message}</span> : null}
      </label>
      <label className="block text-sm font-medium text-ink">
        {t("address.label")}
        <input className={inputClass} {...register("label")} />
      </label>
      <label className="block text-sm font-medium text-ink">
        {t("address.phone")}
        <input className={inputClass} type="tel" {...register("phone")} dir="ltr" />
      </label>
      <label className="block text-sm font-medium text-ink">
        {t("address.country")} *
        <input className={inputClass} {...register("country")} dir="ltr" maxLength={2} />
        {errors.country ? <span role="alert" className="mt-1 block text-sm text-danger">{errors.country.message}</span> : null}
      </label>
      <label className="block text-sm font-medium text-ink">
        {t("address.city")} *
        <input className={inputClass} {...register("city")} aria-invalid={!!errors.city} />
        {errors.city ? <span role="alert" className="mt-1 block text-sm text-danger">{errors.city.message}</span> : null}
      </label>
      <label className="block text-sm font-medium text-ink">
        {t("address.area")}
        <input className={inputClass} {...register("area")} />
      </label>
      <label className="block text-sm font-medium text-ink sm:col-span-2">
        {t("address.street")} *
        <input className={inputClass} {...register("street")} aria-invalid={!!errors.street} />
        {errors.street ? <span role="alert" className="mt-1 block text-sm text-danger">{errors.street.message}</span> : null}
      </label>
      <label className="block text-sm font-medium text-ink">
        {t("address.building")}
        <input className={inputClass} {...register("building")} />
      </label>
      <label className="block text-sm font-medium text-ink">
        {t("address.apartment")}
        <input className={inputClass} {...register("apartment")} />
      </label>
      <label className="block text-sm font-medium text-ink sm:col-span-2">
        {t("address.notes")}
        <textarea className={inputClass} rows={2} {...register("notes")} />
      </label>
      <label className="flex items-center gap-2 text-sm text-ink sm:col-span-2">
        <input type="checkbox" className="h-5 w-5 accent-teal-700" {...register("is_default")} />
        {t("address.isDefault")}
      </label>
      <div className="sm:col-span-2">
        <button
          type="submit"
          disabled={isSubmitting}
          className="min-h-11 rounded-lg bg-brand px-6 py-2.5 font-medium text-white hover:bg-brand-dark disabled:opacity-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand"
        >
          {submitLabel}
        </button>
      </div>
    </form>
  );
}
