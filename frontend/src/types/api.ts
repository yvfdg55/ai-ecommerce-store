/**
 * أنواع API — مطابقة حرفيًا لمسلسلات الخلفية (backend/apps/serializers.py).
 * كل قيمة مالية تصل كنص Decimal من الخادم وتُنسَّق للعرض فقط هنا،
 * ولا تُستخدم أبدًا في أي حساب تجاري محلي (docs/11 §2/§8).
 */

export type Locale = "ar" | "en";
export type Direction = "rtl" | "ltr";

/** خطأ موحّد من العميل المركزي — راجع services/http.ts */
export interface ApiErrorBody {
  detail?: string;
  code?: string;
  [key: string]: unknown;
}

/* ---------------- الحسابات ---------------- */

export interface User {
  id: number;
  email: string;
  full_name: string;
  phone: string;
  is_active: boolean;
  date_joined: string;
  email_verified_at: string | null;
  roles: string[];
}

export interface Role {
  id: number;
  code: string;
  name_ar: string;
  description: string;
  is_active: boolean;
}

export interface AuthPayload {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user: User;
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface Address {
  id: number;
  label: string;
  recipient_name: string;
  phone: string;
  country: string;
  city: string;
  area: string;
  street: string;
  building: string;
  apartment: string;
  notes: string;
  is_default: boolean;
  created_at: string;
}

export interface AddressInput {
  label?: string | undefined;
  recipient_name: string;
  phone?: string | undefined;
  country: string;
  city: string;
  area?: string | undefined;
  street: string;
  building?: string | undefined;
  apartment?: string | undefined;
  notes?: string | undefined;
  is_default?: boolean | undefined;
}

export interface RegisterInput {
  email: string;
  password: string;
  full_name?: string | undefined;
  phone?: string | undefined;
}

export interface LoginInput {
  email: string;
  password: string;
}

/* ---------------- الكتالوج ---------------- */

export interface Category {
  id: number;
  name: string;
  slug: string;
  parent: number | null;
  description: string;
  sort_order: number;
  is_active: boolean;
}

export interface Variant {
  id: number;
  sku: string;
  name: string;
  option_values: Record<string, string>;
  price: string;
  compare_at_price: string | null;
  is_active: boolean;
  /** الكمية المتاحة — عدد صحيح من خدمة المخزون */
  available: number;
  /** حقول إدارية تظهر للموظفين فقط */
  cost_price?: string | null;
  weight_grams?: number | null;
  barcode?: string;
}

export interface Product {
  id: number;
  name: string;
  slug: string;
  short_description: string;
  description: string;
  category: number | null;
  category_name: string | null;
  status: string;
  is_featured: boolean;
  attributes: Record<string, unknown>;
  variants: Variant[];
  created_at: string;
}

/* ---------------- السلة ---------------- */

export interface CartItem {
  id: number;
  variant: number;
  sku: string;
  product_name: string;
  unit_price: string;
  quantity: number;
  line_total: string;
}

export interface Cart {
  id: number;
  items: CartItem[];
  subtotal: string;
  items_count: number;
  updated_at: string;
}

/* ---------------- الطلبات ---------------- */

export type OrderStatus =
  | "pending_payment"
  | "paid"
  | "processing"
  | "shipped"
  | "delivered"
  | "completed"
  | "cancelled"
  | "returned";

export interface OrderItem {
  id: number;
  product_name_snapshot: string;
  variant_sku_snapshot: string;
  unit_price: string;
  quantity: number;
  line_total: string;
}

export interface Order {
  id: string;
  order_number: string;
  status: OrderStatus;
  subtotal: string;
  discount_total: string;
  shipping_total: string;
  tax_total: string;
  grand_total: string;
  currency: string;
  shipping_address_snapshot: Record<string, unknown>;
  items: OrderItem[];
  placed_at: string;
  paid_at: string | null;
  cancelled_at: string | null;
}

export interface OrderHistoryEntry {
  id: number;
  from_status: string;
  to_status: string;
  reason: string;
  created_at: string;
}

/* ---------------- المدفوعات ---------------- */

export interface Payment {
  id: string;
  order: string;
  provider: string;
  provider_payment_id: string;
  amount: string;
  currency: string;
  status: string;
  checkout_url: string;
  failure_reason: string;
  paid_at: string | null;
  created_at: string;
}

export interface Refund {
  id: string;
  payment: string;
  amount: string;
  reason: string;
  status: string;
  provider_refund_id: string;
  created_at: string;
}

/* ---------------- الشحن ---------------- */

export interface ShippingQuote {
  method_id: number;
  code: string;
  name: string;
  price: string;
  is_free: boolean;
  estimated_days_min: number;
  estimated_days_max: number;
}

export interface Shipment {
  id: number;
  order: string;
  method: number;
  tracking_number: string;
  carrier: string;
  status: string;
  cost: string;
  dispatched_at: string | null;
  delivered_at: string | null;
  created_at: string;
}

/* ---------------- التقييمات ---------------- */

export interface Review {
  id: number;
  product: number;
  author_name: string;
  rating: number;
  title: string;
  body: string;
  is_verified_purchase: boolean;
  status: string;
  created_at: string;
}

export interface ProductReviews {
  average: string | null;
  count: number;
  results: Review[];
}

/* ---------------- الإشعارات ---------------- */

export interface AppNotification {
  id: number;
  channel: string;
  template_code: string;
  subject: string;
  body: string;
  status: string;
  read_at: string | null;
  created_at: string;
}

/* ---------------- الذكاء الاصطناعي (مستوى 0 — قراءة/اقتراح فقط) ---------------- */

export interface RecommendationItem {
  product_id: number;
  name: string;
  slug: string;
  category_id: number | null;
  price: string | null;
  score: number | null;
}

export interface RecommendationsResult {
  items: RecommendationItem[];
  source: string;
  task: string;
}

export interface SemanticSearchResult {
  items: RecommendationItem[];
  source: string;
  task: string;
  expanded_terms: string[];
}

export interface AssistantResult {
  answer: string;
  grounded: boolean;
  source: string;
  task: string;
  sources_count?: number;
}

export interface SentimentResult {
  label: "positive" | "negative" | "neutral";
  positive_hits: number;
  negative_hits: number;
  task: string;
}

export interface SalesForecast {
  days_ahead: number;
  daily_baseline_revenue: string;
  expected_total: string;
  history_points: number;
  note: string;
}

export interface InventoryForecastItem {
  variant_id: number;
  sku: string;
  quantity_available: number;
  units_sold_30d: number;
  estimated_days_left: number | null;
  suggested_reorder_qty: number;
  below_threshold: boolean;
}

export interface InventoryForecastResult {
  items: InventoryForecastItem[];
  task: string;
}

export interface FraudSignal {
  user_id: number;
  score: number;
  level: "low" | "medium" | "high";
  signals: string[];
  recent_orders: number;
  human_review_required: boolean;
  note: string;
}

export interface CustomerRfm {
  user_id: number;
  segment: string;
  recency_days: number | null;
  order_count: number;
  total_spent: string;
}

export interface ProductSentiment {
  product_id: number;
  average_rating: number | null;
  reviews_count: number;
  distribution: Record<string, number>;
}

export interface AiDraft {
  id: number;
  draft_type: string;
  content: string;
  source_summary: string;
  is_approved: boolean;
  reviewed_by: number | null;
  decision: number | null;
  created_at: string;
}

export interface AiDecisionLog {
  id: number;
  task_type: string;
  risk_level: number;
  status: string;
  provider: string;
  model_name: string;
  input_summary: Record<string, unknown>;
  output_summary: Record<string, unknown>;
  human_decision_by: number | null;
  human_note: string;
  latency_ms: number | null;
  failure_reason: string;
  created_at: string;
}

export interface AiKillSwitch {
  task_type: string;
  is_enabled: boolean;
  reason: string;
  updated_by: number | null;
  updated_at: string;
}

/* ---------------- التسويق والتحليلات والإدارة ---------------- */

export interface CouponValidation {
  code: string;
  discount: string;
  discount_type: string;
}

export interface Coupon {
  id: number;
  code: string;
  description: string;
  discount_type: string;
  discount_value: string;
  min_order_amount: string;
  max_discount_amount: string | null;
  starts_at: string | null;
  ends_at: string | null;
  usage_limit: number | null;
  used_count: number;
  per_user_limit: number | null;
  is_active: boolean;
}

export interface Campaign {
  id: number;
  name: string;
  channel: string;
  subject: string;
  body: string;
  status: string;
  scheduled_at: string | null;
  sent_at: string | null;
  created_at: string;
}

export interface SalesSummary {
  days: number;
  revenue: string;
  orders: number;
  by_status: Record<string, number>;
}

export interface TopProduct {
  product_id: number;
  name: string;
  units: number;
  revenue: string;
}

export interface StockLevel {
  id: number;
  variant: number;
  sku: string;
  quantity_available: number;
  quantity_reserved: number;
  low_stock_threshold: number;
  is_low_stock: boolean;
}

export interface StockMovement {
  id: number;
  variant: number;
  sku: string;
  movement_type: string;
  quantity_delta: number;
  balance_available_after: number;
  balance_reserved_after: number;
  reference_type: string;
  reference_id: string;
  reason: string;
  created_at: string;
}

export interface AuditLogEntry {
  id: number;
  actor_type: string;
  actor_id: string;
  action: string;
  entity_type: string;
  entity_id: string;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface DetailedHealth {
  status: string;
  checks: { database: boolean; outbox_pending: number };
}

export interface OutboxPendingItem {
  id: string;
  event_type: string;
  aggregate: string;
  attempts: number;
  created_at: string;
}
