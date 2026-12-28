/**
 * خدمات API حسب المجال — المكونات لا تعرف عناوين خامًا (docs/11 §2/§8).
 * كل دالة ترجع بيانات الخادم كما هي؛ لا منطق تجاري محلي هنا إطلاقًا.
 */
import { apiRequest } from "@/services/http";
import type {
  Address,
  AddressInput,
  AiDecisionLog,
  AiDraft,
  AiKillSwitch,
  AppNotification,
  AssistantResult,
  AuditLogEntry,
  AuthPayload,
  Cart,
  CartItem,
  Campaign,
  Category,
  Coupon,
  CouponValidation,
  CustomerRfm,
  DetailedHealth,
  FraudSignal,
  InventoryForecastItem,
  InventoryForecastResult,
  LoginInput,
  Order,
  OrderHistoryEntry,
  OutboxPendingItem,
  Payment,
  Product,
  ProductReviews,
  ProductSentiment,
  RecommendationsResult,
  Refund,
  RegisterInput,
  Review,
  SalesForecast,
  SalesSummary,
  SemanticSearchResult,
  SentimentResult,
  Shipment,
  ShippingQuote,
  StockLevel,
  StockMovement,
  TokenPair,
  TopProduct,
  User,
  Role,
  Variant,
} from "@/types/api";

export interface AuthContext {
  token: string | null;
}

const auth = (ctx: AuthContext): { token: string | null } => ({ token: ctx.token });

/* ---------------- المصادقة والحساب ---------------- */

export const authService = {
  register: (input: RegisterInput) =>
    apiRequest<AuthPayload>("/accounts/register/", { method: "POST", body: input }),
  login: (input: LoginInput) => apiRequest<AuthPayload>("/accounts/login/", { method: "POST", body: input }),
  refresh: (refreshToken: string) =>
    apiRequest<TokenPair>("/accounts/refresh/", { method: "POST", body: { refresh_token: refreshToken } }),
  logout: (ctx: AuthContext) => apiRequest<null>("/accounts/logout/", { method: "POST", ...auth(ctx) }),
  me: (ctx: AuthContext) => apiRequest<User>("/accounts/me/", auth(ctx)),
  listAddresses: (ctx: AuthContext) => apiRequest<Address[]>("/accounts/addresses/", auth(ctx)),
  createAddress: (ctx: AuthContext, input: AddressInput) =>
    apiRequest<Address>("/accounts/addresses/", { method: "POST", body: input, ...auth(ctx) }),
  adminUsers: (ctx: AuthContext) => apiRequest<User[]>("/accounts/admin/users/", auth(ctx)),
  adminRoles: (ctx: AuthContext) => apiRequest<Role[]>("/accounts/roles/", auth(ctx)),
  assignRole: (ctx: AuthContext, userId: number, roleCode: string) =>
    apiRequest<{ detail: string; role: string }>(`/accounts/admin/users/${userId}/roles/`, {
      method: "POST",
      body: { role_code: roleCode },
      ...auth(ctx),
    }),
  revokeRole: (ctx: AuthContext, userId: number, roleCode: string) =>
    apiRequest<null>(`/accounts/admin/users/${userId}/roles/?role_code=${encodeURIComponent(roleCode)}`, {
      method: "DELETE",
      ...auth(ctx),
    }),
};

/* ---------------- الكتالوج والبحث ---------------- */

export interface ProductListParams {
  q?: string | undefined;
  category?: number | null;
}

export const catalogService = {
  categories: () => apiRequest<Category[]>("/catalog/categories/"),
  products: (params: ProductListParams = {}) => {
    const query = new URLSearchParams();
    if (params.q) query.set("q", params.q);
    if (params.category != null) query.set("category", String(params.category));
    const suffix = query.toString() ? `?${query.toString()}` : "";
    return apiRequest<Product[]>(`/catalog/products/${suffix}`);
  },
  adminProducts: (ctx: AuthContext) => apiRequest<Product[]>("/catalog/products/manage/", auth(ctx)),
  product: (id: number) => apiRequest<Product>(`/catalog/products/${id}/`),
  createCategory: (ctx: AuthContext, input: { name: string; slug?: string; description?: string; sort_order?: number }) =>
    apiRequest<Category>("/catalog/categories/", { method: "POST", body: input, ...auth(ctx) }),
  createProduct: (ctx: AuthContext, input: Record<string, unknown>) =>
    apiRequest<Product>("/catalog/products/create/", { method: "POST", body: input, ...auth(ctx) }),
  updateProduct: (ctx: AuthContext, id: number, input: Record<string, unknown>) =>
    apiRequest<Product>(`/catalog/products/${id}/`, { method: "PATCH", body: input, ...auth(ctx) }),
  deleteProduct: (ctx: AuthContext, id: number) =>
    apiRequest<null>(`/catalog/products/${id}/`, { method: "DELETE", ...auth(ctx) }),
  createVariant: (ctx: AuthContext, productId: number, input: Record<string, unknown>) =>
    apiRequest<Variant>(`/catalog/products/${productId}/variants/`, { method: "POST", body: input, ...auth(ctx) }),
};

export const reviewsService = {
  forProduct: (productId: number) => apiRequest<ProductReviews>(`/reviews/products/${productId}/`),
  create: (ctx: AuthContext, productId: number, input: { rating: number; title?: string | undefined; body?: string | undefined }) =>
    apiRequest<Review>(`/reviews/products/${productId}/create/`, {
      method: "POST",
      body: input,
      ...auth(ctx),
    }),
};

/* ---------------- السلة والطلبات ---------------- */

export const cartService = {
  get: (ctx: AuthContext) => apiRequest<Cart>("/cart/", auth(ctx)),
  addItem: (ctx: AuthContext, variantId: number, quantity: number) =>
    apiRequest<CartItem>("/cart/items/", { method: "POST", body: { variant_id: variantId, quantity }, ...auth(ctx) }),
  setQuantity: (ctx: AuthContext, variantId: number, quantity: number) =>
    apiRequest<CartItem | null>(`/cart/items/${variantId}/quantity/`, {
      method: "POST",
      body: { quantity },
      ...auth(ctx),
    }),
};

export const ordersService = {
  create: (ctx: AuthContext, addressId: number, idempotencyKey: string, notes = "") =>
    apiRequest<Order>("/orders/", {
      method: "POST",
      body: { address_id: addressId, notes },
      idempotencyKey,
      ...auth(ctx),
    }),
  mine: (ctx: AuthContext) => apiRequest<Order[]>("/orders/mine/", auth(ctx)),
  detail: (ctx: AuthContext, orderId: string) => apiRequest<Order>(`/orders/${orderId}/`, auth(ctx)),
  cancel: (ctx: AuthContext, orderId: string) =>
    apiRequest<Order>(`/orders/${orderId}/cancel/`, { method: "POST", body: {}, ...auth(ctx) }),
  history: (ctx: AuthContext, orderId: string) =>
    apiRequest<OrderHistoryEntry[]>(`/orders/${orderId}/history/`, auth(ctx)),
};

/* ---------------- المدفوعات والشحن ---------------- */

export const paymentsService = {
  initiate: (ctx: AuthContext, orderId: string, idempotencyKey: string) =>
    apiRequest<Payment>(`/payments/orders/${orderId}/initiate/`, {
      method: "POST",
      body: {},
      idempotencyKey,
      ...auth(ctx),
    }),
  mine: (ctx: AuthContext) => apiRequest<Payment[]>("/payments/mine/", auth(ctx)),
  requestRefund: (ctx: AuthContext, paymentId: string, amount: string, reason = "") =>
    apiRequest<Refund>(`/payments/${paymentId}/refund-requests/`, {
      method: "POST",
      body: { amount, reason },
      ...auth(ctx),
    }),
};

export const shippingService = {
  quote: (input: { subtotal: string; country?: string; region?: string }) =>
    apiRequest<ShippingQuote[]>("/shipping/quote/", { method: "POST", body: input }),
  mineForOrder: (ctx: AuthContext, orderId: string) =>
    apiRequest<Shipment>(`/shipping/orders/${orderId}/mine/`, auth(ctx)),
};

/* ---------------- التسويق والإشعارات ---------------- */

export const marketingService = {
  coupons: (ctx: AuthContext) => apiRequest<Coupon[]>("/marketing/coupons/", auth(ctx)),
  createCoupon: (ctx: AuthContext, input: Record<string, unknown>) =>
    apiRequest<Coupon>("/marketing/coupons/", { method: "POST", body: input, ...auth(ctx) }),
  campaigns: (ctx: AuthContext) => apiRequest<Campaign[]>("/marketing/campaigns/", auth(ctx)),
  createCampaign: (ctx: AuthContext, input: Record<string, unknown>) =>
    apiRequest<Campaign>("/marketing/campaigns/", { method: "POST", body: input, ...auth(ctx) }),
  updateCampaign: (ctx: AuthContext, id: number, input: Record<string, unknown>) =>
    apiRequest<Campaign>(`/marketing/campaigns/${id}/`, { method: "PATCH", body: input, ...auth(ctx) }),
  deleteCampaign: (ctx: AuthContext, id: number) =>
    apiRequest<null>(`/marketing/campaigns/${id}/`, { method: "DELETE", ...auth(ctx) }),
  validateCoupon: (ctx: AuthContext, code: string, subtotal: string) =>
    apiRequest<CouponValidation>("/marketing/coupons/validate/", {
      method: "POST",
      body: { code, subtotal },
      ...auth(ctx),
    }),
};

export const notificationsService = {
  mine: (ctx: AuthContext) => apiRequest<AppNotification[]>("/notifications/mine/", auth(ctx)),
  markRead: (ctx: AuthContext, notificationId: number) =>
    apiRequest<AppNotification>(`/notifications/${notificationId}/read/`, {
      method: "POST",
      body: {},
      ...auth(ctx),
    }),
};

/* ---------------- الذكاء الاصطناعي (مستوى 0 + حوكمة للموظفين) ---------------- */

export const aiService = {
  recommendations: (ctx: AuthContext, productId?: number | null, limit = 8) => {
    const query = new URLSearchParams({ limit: String(limit) });
    if (productId != null) query.set("product_id", String(productId));
    return apiRequest<RecommendationsResult>(`/ai/recommendations/?${query.toString()}`, auth(ctx));
  },
  search: (ctx: AuthContext, q: string, limit = 12) => {
    const query = new URLSearchParams({ q, limit: String(limit) });
    // البحث الذكي يملك سقوطًا آمنًا للبحث التقليدي؛ لا نؤخره بإعادة محاولات GET.
    return apiRequest<SemanticSearchResult>(`/ai/search/?${query.toString()}`, { ...auth(ctx), retryable: false });
  },
  assistant: (ctx: AuthContext, question: string) =>
    apiRequest<AssistantResult>("/ai/assistant/", { method: "POST", body: { question }, ...auth(ctx) }),
  sentiment: (ctx: AuthContext, text: string) =>
    apiRequest<SentimentResult>("/ai/sentiment/", { method: "POST", body: { text }, ...auth(ctx) }),
  productSentiment: (ctx: AuthContext, productId: number) =>
    apiRequest<ProductSentiment>(`/ai/sentiment/products/${productId}/`, auth(ctx)),
  customerRfm: (ctx: AuthContext, userId: number) =>
    apiRequest<CustomerRfm>(`/ai/customers/${userId}/rfm/`, auth(ctx)),
  salesForecast: (ctx: AuthContext, days = 7) =>
    apiRequest<SalesForecast>(`/ai/forecast/sales/?days=${days}`, auth(ctx)),
  inventoryForecast: (ctx: AuthContext, horizon = 14) =>
    apiRequest<InventoryForecastResult>(`/ai/forecast/inventory/?horizon_days=${horizon}`, auth(ctx)),
  fraudSignal: (ctx: AuthContext, userId: number) =>
    apiRequest<FraudSignal>(`/ai/fraud/users/${userId}/signal/`, auth(ctx)),
  drafts: (ctx: AuthContext) => apiRequest<AiDraft[]>("/ai/drafts/", auth(ctx)),
  createDraft: (ctx: AuthContext, input: { draft_type: string; content: string; source_summary?: string }) =>
    apiRequest<AiDraft>("/ai/drafts/", { method: "POST", body: input, ...auth(ctx) }),
  reviewDraft: (ctx: AuthContext, draftId: number, approve: boolean, note = "") =>
    apiRequest<AiDraft>(`/ai/drafts/${draftId}/review/`, { method: "POST", body: { approve, note }, ...auth(ctx) }),
  decisions: (ctx: AuthContext, task = "") =>
    apiRequest<AiDecisionLog[]>(`/ai/decisions/${task ? `?task=${encodeURIComponent(task)}` : ""}`, auth(ctx)),
  killSwitches: (ctx: AuthContext) => apiRequest<AiKillSwitch[]>("/ai/kill-switch/", auth(ctx)),
  updateKillSwitch: (ctx: AuthContext, input: { task_type: string; is_enabled: boolean; reason?: string }) =>
    apiRequest<AiKillSwitch>("/ai/kill-switch/update/", { method: "POST", body: input, ...auth(ctx) }),
};

/* ---------------- الإدارة والتحليلات والمخزون ---------------- */

export const adminService = {
  detailedHealth: () => apiRequest<DetailedHealth>("/adminops/health/detailed/"),
  auditLogs: (ctx: AuthContext, action = "") =>
    apiRequest<AuditLogEntry[]>(`/adminops/audit-logs/${action ? `?action=${encodeURIComponent(action)}` : ""}`, auth(ctx)),
  outboxPending: (ctx: AuthContext) => apiRequest<OutboxPendingItem[]>("/adminops/outbox/pending/", auth(ctx)),
  salesSummary: (ctx: AuthContext, days = 30) =>
    apiRequest<SalesSummary>(`/analytics/reports/sales-summary/?days=${days}`, auth(ctx)),
  topProducts: (ctx: AuthContext) => apiRequest<TopProduct[]>("/analytics/reports/top-products/", auth(ctx)),
  stockLevels: (ctx: AuthContext) => apiRequest<StockLevel[]>("/inventory/levels/", auth(ctx)),
  stockMovements: (ctx: AuthContext, variantId?: number | null) =>
    apiRequest<StockMovement[]>(`/inventory/movements/${variantId != null ? `?variant=${variantId}` : ""}`, auth(ctx)),
  adjustStock: (ctx: AuthContext, input: { variant_id: number; delta: number; reason: string }) =>
    apiRequest<StockMovement>("/inventory/adjust/", { method: "POST", body: input, ...auth(ctx) }),
  inventoryForecastItems: async (ctx: AuthContext): Promise<InventoryForecastItem[]> =>
    (await aiService.inventoryForecast(ctx)).items,
};
