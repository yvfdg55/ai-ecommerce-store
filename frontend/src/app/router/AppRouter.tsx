/**
 * موجه التطبيق (docs/11 §5):
 * - عامة: /، /products، /products/:id، /search، /assistant
 * - عميل: /account، /account/orders، /orders/:id (مصادقة)
 * - شراء: /cart، /checkout
 * - إدارة: /admin (Lazy منفصل الحزمة) — الواجهة تخفي ولا تحمي
 */
import { lazy, Suspense } from "react";
import { Link, Route, Routes } from "react-router-dom";

import { AppLayout } from "@/components/layout/AppLayout";
import { LoadingState } from "@/components/common/ui";
import { LoginPage, RegisterPage, RequireAuth } from "@/features/authentication/AuthPages";
import { HomePage, ProductDetailPage, ProductListPage } from "@/features/catalog/CatalogPages";
import { SearchPage } from "@/features/search/SearchPage";
import { AssistantPage } from "@/features/ai-assistant/AssistantPage";
import { CartPage } from "@/features/cart/CartPage";
import { CheckoutPage } from "@/features/checkout/CheckoutPage";
import { AccountPage, OrderDetailPage, OrdersPage } from "@/features/orders/OrderPages";
import { useLocale } from "@/i18n";

const AdminPage = lazy(() => import("@/admin/AdminPage").then((m) => ({ default: m.AdminPage })));

function NotFoundPage() {
  const { t } = useLocale();
  return (
    <section className="py-10 text-center">
      <h1 className="text-2xl font-bold">{t("notFound.title")}</h1>
      <p className="mt-4">
        <Link to="/" className="font-medium text-brand-dark underline focus:outline-none focus-visible:ring-2 focus-visible:ring-brand rounded">
          {t("notFound.back")}
        </Link>
      </p>
    </section>
  );
}

export function AppRouter() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route path="/" element={<HomePage />} />
        <Route path="/products" element={<ProductListPage />} />
        <Route path="/products/:id" element={<ProductDetailPage />} />
        <Route path="/search" element={<SearchPage />} />
        <Route path="/assistant" element={<AssistantPage />} />
        <Route path="/cart" element={<CartPage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route
          path="/checkout"
          element={
            <RequireAuth>
              <CheckoutPage />
            </RequireAuth>
          }
        />
        <Route
          path="/account"
          element={
            <RequireAuth>
              <AccountPage />
            </RequireAuth>
          }
        />
        <Route
          path="/account/orders"
          element={
            <RequireAuth>
              <OrdersPage />
            </RequireAuth>
          }
        />
        <Route
          path="/orders/:id"
          element={
            <RequireAuth>
              <OrderDetailPage />
            </RequireAuth>
          }
        />
        <Route
          path="/admin"
          element={
            <RequireAuth>
              <Suspense fallback={<LoadingState />}>
                <AdminPage />
              </Suspense>
            </RequireAuth>
          }
        />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
