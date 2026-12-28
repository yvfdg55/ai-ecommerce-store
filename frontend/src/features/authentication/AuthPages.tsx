/**
 * مصادقة: دخول/تسجيل عبر RHF+Zod. عند النجاح تُحفظ الجلسة في Zustand
 * ويُعاد توجيه المستخدم للمسار المطلوب سابقًا أو الرئيسية.
 * التحقق الخادمي (قوة كلمة المرور، قفل الحساب) ملزم ويظهر خطؤه كما هو.
 */
import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { z } from "zod";

import { Alert, ErrorState } from "@/components/common/ui";
import { useLocale } from "@/i18n";
import { authService } from "@/services/api";
import { useSessionStore } from "@/store/session";
import type { ReactNode } from "react";

const loginSchema = z.object({
  email: z.string().email(),
  password: z.string().min(1),
});

const registerSchema = z.object({
  email: z.string().email(),
  password: z.string().min(10).max(128),
  full_name: z.string().max(150).optional(),
  phone: z.string().max(32).optional(),
});

type LoginValues = z.infer<typeof loginSchema>;
type RegisterValues = z.infer<typeof registerSchema>;

const inputClass =
  "mt-1 block w-full min-h-11 rounded-lg border border-slate-300 px-3 py-2 text-ink focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand-light";

function useRedirectAfterAuth(): string {
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from;
  return typeof from === "string" && from.startsWith("/") ? from : "/";
}

export function LoginPage() {
  const { t } = useLocale();
  const navigate = useNavigate();
  const redirectTo = useRedirectAfterAuth();
  const setAuth = useSessionStore((s) => s.setAuth);
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<LoginValues>({ resolver: zodResolver(loginSchema) });

  const mutation = useMutation({
    mutationFn: (values: LoginValues) => authService.login(values),
    onSuccess: (payload) => {
      setAuth(payload);
      navigate(redirectTo, { replace: true });
    },
  });

  return (
    <section className="mx-auto max-w-md">
      <h1 className="text-2xl font-bold">{t("auth.login.title")}</h1>
      {mutation.isError ? (
        <div className="mt-4">
          <Alert tone="error">{t("auth.failed")}</Alert>
        </div>
      ) : null}
      <form noValidate className="mt-6 space-y-4" onSubmit={(e) => { void handleSubmit((v) => mutation.mutate(v))(e); }}>
        <label className="block text-sm font-medium">
          {t("auth.email")}
          <input className={inputClass} type="email" autoComplete="email" dir="ltr" {...register("email")} aria-invalid={!!errors.email} />
          {errors.email ? <span role="alert" className="mt-1 block text-danger">{errors.email.message}</span> : null}
        </label>
        <label className="block text-sm font-medium">
          {t("auth.password")}
          <input className={inputClass} type="password" autoComplete="current-password" dir="ltr" {...register("password")} aria-invalid={!!errors.password} />
          {errors.password ? <span role="alert" className="mt-1 block text-danger">{errors.password.message}</span> : null}
        </label>
        <button
          type="submit"
          disabled={mutation.isPending}
          className="min-h-11 w-full rounded-lg bg-brand px-5 py-2.5 font-medium text-white hover:bg-brand-dark disabled:opacity-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand"
        >
          {t("auth.loginSubmit")}
        </button>
      </form>
      <p className="mt-4 text-sm text-muted">
        {t("auth.noAccount")}{" "}
        <Link to="/register" className="font-medium text-brand-dark underline">
          {t("nav.register")}
        </Link>
      </p>
    </section>
  );
}

export function RegisterPage() {
  const { t } = useLocale();
  const navigate = useNavigate();
  const redirectTo = useRedirectAfterAuth();
  const setAuth = useSessionStore((s) => s.setAuth);
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<RegisterValues>({ resolver: zodResolver(registerSchema) });

  const mutation = useMutation({
    mutationFn: (values: RegisterValues) => authService.register(values),
    onSuccess: (payload) => {
      setAuth(payload);
      navigate(redirectTo, { replace: true });
    },
  });

  return (
    <section className="mx-auto max-w-md">
      <h1 className="text-2xl font-bold">{t("auth.register.title")}</h1>
      {mutation.isError ? (
        <div className="mt-4">
          <ErrorState error={mutation.error} />
        </div>
      ) : null}
      <form noValidate className="mt-6 space-y-4" onSubmit={(e) => { void handleSubmit((v) => mutation.mutate(v))(e); }}>
        <label className="block text-sm font-medium">
          {t("auth.fullName")}
          <input className={inputClass} autoComplete="name" {...register("full_name")} />
        </label>
        <label className="block text-sm font-medium">
          {t("auth.email")} *
          <input className={inputClass} type="email" autoComplete="email" dir="ltr" {...register("email")} aria-invalid={!!errors.email} />
          {errors.email ? <span role="alert" className="mt-1 block text-danger">{errors.email.message}</span> : null}
        </label>
        <label className="block text-sm font-medium">
          {t("auth.password")} *
          <input className={inputClass} type="password" autoComplete="new-password" dir="ltr" {...register("password")} aria-invalid={!!errors.password} />
          {errors.password ? <span role="alert" className="mt-1 block text-danger">{errors.password.message}</span> : null}
        </label>
        <label className="block text-sm font-medium">
          {t("auth.phone")}
          <input className={inputClass} type="tel" autoComplete="tel" dir="ltr" {...register("phone")} />
        </label>
        <button
          type="submit"
          disabled={mutation.isPending}
          className="min-h-11 w-full rounded-lg bg-brand px-5 py-2.5 font-medium text-white hover:bg-brand-dark disabled:opacity-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand"
        >
          {t("auth.registerSubmit")}
        </button>
      </form>
      <p className="mt-4 text-sm text-muted">
        {t("auth.haveAccount")}{" "}
        <Link to="/login" className="font-medium text-brand-dark underline">
          {t("nav.login")}
        </Link>
      </p>
    </section>
  );
}

/** حماية مسارات العميل: بلا جلسة يُحوَّل للدخول مع حفظ المسار المطلوب. الخادم يتحقق دائمًا. */
export function RequireAuth({ children }: { children: ReactNode }) {
  const token = useSessionStore((s) => s.accessToken);
  const location = useLocation();
  if (!token) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  return <>{children}</>;
}
