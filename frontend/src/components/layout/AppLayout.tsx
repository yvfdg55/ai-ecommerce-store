/**
 * تخطيط عام: Header (تنقل + بحث + سلة مصغرة + حساب + لغة) وFooter.
 * صلاحيات الإدارة تُعرض بصريًا فقط من roles الجلسة — الخادم يقرر دائمًا.
 */
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import type { FormEvent, ReactNode } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";

import { useLocale } from "@/i18n";
import { authService, cartService } from "@/services/api";
import { authContext } from "@/store/session";
import { useSessionStore } from "@/store/session";

const STAFF_ROLES = ["support_agent", "product_manager", "inventory_manager", "marketing_manager", "finance_manager", "administrator"];

export function AppLayout({ children }: { children?: ReactNode }) {
  const { t, locale, toggleLocale } = useLocale();
  const navigate = useNavigate();
  const user = useSessionStore((s) => s.user);
  const clear = useSessionStore((s) => s.clear);
  const token = useSessionStore((s) => s.accessToken);
  const [query, setQuery] = useState("");
  const [menuOpen, setMenuOpen] = useState(false);

  const cartQuery = useQuery({
    queryKey: ["cart", token ?? "guest"],
    queryFn: () => cartService.get(authContext()),
    enabled: true,
  });

  const itemsCount = cartQuery.data?.items_count ?? 0;
  const isStaff = Boolean(user?.roles.some((role) => STAFF_ROLES.includes(role)));

  function onSearch(event: FormEvent) {
    event.preventDefault();
    const trimmed = query.trim();
    navigate(trimmed ? `/search?q=${encodeURIComponent(trimmed)}` : "/products");
    setMenuOpen(false);
  }

  async function onLogout() {
    try {
      await authService.logout(authContext());
    } catch {
      // الخادم قد يرفض جلسة منتهية — المسح المحلي يتم على أي حال
    }
    clear();
    navigate("/");
  }

  const navLinkClass = ({ isActive }: { isActive: boolean }) =>
    `inline-flex min-h-11 items-center rounded-lg px-3 py-2 text-sm font-medium focus:outline-none focus-visible:ring-2 focus-visible:ring-brand ${
      isActive ? "bg-brand-light text-brand-dark" : "text-ink hover:bg-slate-100"
    }`;

  return (
    <div className="flex min-h-screen flex-col bg-slate-50 font-sans text-ink">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:start-2 focus:top-2 focus:z-50 focus:rounded-lg focus:bg-brand focus:px-4 focus:py-2 focus:text-white"
      >
        {t("nav.products")}
      </a>
      <header className="sticky top-0 z-40 border-b border-slate-200/80 bg-white/90 shadow-sm backdrop-blur-xl">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-2 px-4 py-3">
          <Link to="/" className="me-2 flex items-center gap-2 rounded-xl px-1 text-lg font-bold text-brand-dark focus:outline-none focus-visible:ring-2 focus-visible:ring-brand">
            <span aria-hidden="true" className="grid h-9 w-9 place-items-center rounded-xl bg-brand text-lg font-black text-white shadow-sm">س</span>
            <span>{t("app.name")}</span>
          </Link>

          <nav aria-label={t("app.name")} className="hidden items-center gap-1 lg:flex">
            <NavLink to="/" end className={navLinkClass}>{t("nav.home")}</NavLink>
            <NavLink to="/products" className={navLinkClass}>{t("nav.products")}</NavLink>
            <NavLink to="/search" className={navLinkClass}>{t("nav.search")}</NavLink>
            <NavLink to="/assistant" className={navLinkClass}>{t("nav.assistant")}</NavLink>
          </nav>

          <form onSubmit={onSearch} role="search" className="order-3 flex w-full items-center gap-2 lg:order-none lg:w-auto lg:flex-1 lg:px-4">
            <label className="sr-only" htmlFor="site-search">{t("products.searchPlaceholder")}</label>
            <input
              id="site-search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={t("products.searchPlaceholder")}
              className="min-h-11 w-full rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 shadow-inner transition placeholder:text-slate-400 focus:border-brand focus:bg-white focus:outline-none focus:ring-4 focus:ring-brand-light"
            />
          </form>

          <div className="ms-auto flex items-center gap-1">
            <button
              type="button"
              onClick={toggleLocale}
              aria-label={t("nav.locale")}
              className="min-h-11 rounded-xl px-3 py-2 text-sm font-bold text-ink transition hover:bg-slate-100 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand"
            >
              {locale === "ar" ? "EN" : "ع"}
            </button>
            <NavLink to="/cart" className={(state) => `${navLinkClass(state)} bg-brand-dark text-white hover:bg-brand`} aria-label={`${t("nav.cart")} (${itemsCount})`}>
              {t("nav.cart")}
              <span aria-hidden="true" className="ms-1 rounded-full bg-white/20 px-2 py-0.5 text-xs font-bold text-white">
                {itemsCount}
              </span>
            </NavLink>
            {user ? (
              <>
                <NavLink to="/account" className={navLinkClass}>{t("nav.account")}</NavLink>
                {isStaff ? (
                  <NavLink to="/admin" className={navLinkClass}>{t("nav.admin")}</NavLink>
                ) : null}
                <button
                  type="button"
                  onClick={() => void onLogout()}
                  className="min-h-11 rounded-lg px-3 py-2 text-sm font-medium text-danger hover:bg-red-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-danger"
                >
                  {t("nav.logout")}
                </button>
              </>
            ) : (
              <>
                <NavLink to="/login" className={navLinkClass}>{t("nav.login")}</NavLink>
                <NavLink to="/register" className={navLinkClass}>{t("nav.register")}</NavLink>
              </>
            )}
            <button
              type="button"
              aria-expanded={menuOpen}
              aria-label={t("nav.home")}
              onClick={() => setMenuOpen((open) => !open)}
              className="min-h-11 rounded-lg px-3 py-2 text-lg focus:outline-none focus-visible:ring-2 focus-visible:ring-brand lg:hidden"
            >
              ☰
            </button>
          </div>
        </div>

        {menuOpen ? (
          <nav aria-label={t("nav.home")} className="border-t border-slate-200 px-4 py-2 lg:hidden">
            <div className="flex flex-col">
              <NavLink to="/" end className={navLinkClass} onClick={() => setMenuOpen(false)}>{t("nav.home")}</NavLink>
              <NavLink to="/products" className={navLinkClass} onClick={() => setMenuOpen(false)}>{t("nav.products")}</NavLink>
              <NavLink to="/search" className={navLinkClass} onClick={() => setMenuOpen(false)}>{t("nav.search")}</NavLink>
              <NavLink to="/assistant" className={navLinkClass} onClick={() => setMenuOpen(false)}>{t("nav.assistant")}</NavLink>
              <NavLink to="/cart" className={navLinkClass} onClick={() => setMenuOpen(false)}>{t("nav.cart")}</NavLink>
              {user ? (
                <NavLink to="/account" className={navLinkClass} onClick={() => setMenuOpen(false)}>{t("nav.account")}</NavLink>
              ) : null}
            </div>
          </nav>
        ) : null}
      </header>

      <main id="main-content" className="mx-auto w-full max-w-7xl flex-1 px-4 py-6">
        {children ?? <Outlet />}
      </main>

      <footer className="border-t border-slate-200 bg-surface py-6">
        <div className="mx-auto max-w-7xl px-4 text-center text-sm text-muted">
          <p>{t("footer.rights")}</p>
          <p className="mt-1">{t("footer.note")}</p>
        </div>
      </footer>
    </div>
  );
}
