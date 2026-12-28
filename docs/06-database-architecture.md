# معمارية قاعدة البيانات وهندسة البيانات — AI E-COMMERCE PLATFORM

| البند | القيمة |
|---|---|
| الإصدار | 1.0 (للمراجعة والاعتماد) |
| التاريخ | 2026-12-28 |
| المصدر | `docs/PART-04-DATABASE-ARCHITECTURE.txt` |
| الحالة | تصميم فقط — يُمنع إنشاء أي جدول قبل اعتماد هذه الوثيقة صراحة |
| المرجع | وثائق `00`–`05` |

تغطي هذه الوثيقة مخرجات المرحلة الاثنتي عشرة المطلوبة في بند 13 من الجزء 04، والوثائق العشر في بند 11.

## 1. القرارات الجامعة

| القرار | التفصيل |
|---|---|
| القاعدة الرئيسية | PostgreSQL واحدة (إصدار حديث مدعوم، يُثبَّت رقمه في مرحلة المنصة) |
| الكاش والجلسات والمهام | Redis (كاش + جلسات + Rate Limiting + وسيط Celery) — بلا بيانات مصدرية حقيقية |
| المتجهات | pgvector داخل PostgreSQL نفسها عند تفعيل البحث الدلالي (مرحلة AI لاحقًا) |
| المفاتيح الأساسية | `bigint` متزايد (Identity) للجداول التشغيلية، و`uuid` للجداول المعرضة خارجيًا والمهام غير القابلة للتخمين (طلبات، دفعات، أحداث) |
| الأموال | `numeric(12,2)` دائمًا — ممنوع Float منعًا باتًا (قاعدة 7) |
| التوقيت | `timestamptz` على كل جدول (created_at/updated_at) بتوقيت UTC في التخزين |
| التطبيع | 3NF افتراضيًا؛ Denormalization فقط في طبقة `analytics` المشتقة |
| الحذف | Soft Delete (`deleted_at`) للكيانات التجارية القابلة للأرشفة فقط؛ حذف صلب مقيّد أو ممنوع للمالية والسجلات |

## 2. مخطط العلاقات (ER Diagram)

```mermaid
erDiagram
    users ||--o{ user_addresses : "لديه"
    users ||--o{ user_roles : "يحمل"
    users ||--o{ login_history : "يسجل"
    users ||--o{ carts : "يملك"
    users ||--o{ orders : "يُنشئ"
    users ||--o{ wishlists : "يحفظ"
    users ||--o{ product_reviews : "يكتب"
    users ||--o{ user_events : "ينتج"
    roles ||--o{ user_roles : "يُسند"
    roles ||--o{ permissions : "يمنح"
    categories ||--o{ categories : "أب"
    categories ||--o{ product_categories : "يربط"
    products ||--o{ product_variants : "له"
    products ||--o{ product_categories : "يصنف"
    products ||--o{ product_images : "يعرض"
    products ||--o{ product_attributes : "يوصف"
    products ||--o{ product_tags : "يوسم"
    brands ||--o{ products : "يصنع"
    product_variants ||--o{ inventory : "له مخزون"
    product_variants ||--o{ cart_items : "يضاف"
    product_variants ||--o{ order_items : "يُطلب"
    product_variants ||--o{ inventory_movements : "يتحرك"
    inventory ||--o{ stock_reservations : "يحجز"
    suppliers ||--o{ purchase_orders : "يورد"
    purchase_orders ||--o{ purchase_order_items : "تحوي"
    carts ||--o{ cart_items : "تحوي"
    orders ||--o{ order_items : "تحوي"
    orders ||--o{ order_status_history : "يتتبع"
    orders ||--o{ order_addresses : "يجمّد عنوان"
    orders ||--o{ payments : "يُدفع"
    orders ||--o{ returns : "يُرجع"
    payments ||--o{ payment_transactions : "ينفذ"
    payments ||--o{ refunds : "يُسترد"
    payments ||--o{ payment_webhook_events : "يؤكد"
    orders ||--o{ shipments : "يُشحن"
    shipments ||--o{ shipment_tracking : "يتتبع"
    wishlists ||--o{ wishlist_items : "تحوي"
    coupons ||--o{ coupon_usage : "يُستخدم في طلب"
    marketing_campaigns ||--o{ customer_campaigns : "يستهدف"
```

## 3. تصميم الجداول

ملاحظة منهجية: الجداول المذكورة في الجزء 04 تُعتمد كما هي مع تدقيقات هندسية موثقة في القسم 14 (تسميات، حقول مضافة، فصل مسؤوليات). كل جدول يحمل `id` و`created_at` و`updated_at` افتراضيًا ما لم يُذكر خلافه، وجداول السجلات الإلحاقية (حركات، أحداث، تاريخ حالات) بلا `updated_at` لأنها لا تُعدَّل أبدًا.

### A. المستخدمون والمصادقة

| الجدول | الأعمدة الجوهرية | قيود خاصة |
|---|---|---|
| `users` | email (citext, unique)، password_hash، is_active، email_verified_at، last_login_at | منع تكرار البريد؛ كلمة المرور تجزئة Argon2id فقط |
| `user_profiles` | user_id (FK unique)، full_name، phone، avatar_url، locale، consent_marketing_at | 1:1 مع المستخدم |
| `user_addresses` | user_id، title، recipient_name، phone، country، city، district، address_line، postal_code، is_default | عنوان واحد افتراضي كحد أقصى لكل مستخدم (قيد جزئي) |
| `user_sessions` | user_id، session_key (unique)، ip، user_agent، expires_at، revoked_at | إبطال عند تغيّر دور/كلمة مرور |
| `user_roles` | user_id، role_id، granted_by، granted_at | unique(user_id, role_id) |
| `roles` + `permissions` + `user_permissions` | تعريف الأدوار الثمانية وصلاحياتها الدقيقة واستثناءات فردية موقّعة | انعكاس مصفوفة وثيقة الأمن المحدثة |
| `login_history` | user_id (nullable للزائر)، email_attempted، success، ip، reason | إلحاقي؛ أساس كشف التخمين |

### B. المنتجات والكتالوج

| الجدول | الأعمدة الجوهرية | قيود خاصة |
|---|---|---|
| `brands` | name (unique)، slug (unique) | — |
| `categories` | name، slug (unique)، parent_id (FK ذاتي)، sort_order، is_active | منع دورات أبوية بتحقق خدمة |
| `products` | brand_id، name، slug (unique)، description، status (draft/active/archived)، base_price numeric، cost_price numeric (داخلي)، compare_at_price | أسعار غير سالبة (CHECK)؛ الأرشفة لا الحذف |
| `product_variants` | product_id، sku (unique)، attributes jsonb (مقاس/لون…)، price numeric، cost_price numeric، weight_kg numeric، barcode | سعر المتغير يطغى على الأساس عند وجوده |
| `product_categories` | product_id، category_id | PK مركب يمنع التكرار |
| `product_images` | product_id، variant_id (nullable)، url/storage_key، alt_text، sort_order، is_primary | صورة أساسية واحدة كحد أقصى (قيد جزئي) |
| `product_attributes` + `product_attribute_values` | تعريف سمات (نوع/نطاق) وقيمها للمنتجات | فصل تعريف السمة عن قيمتها |
| `product_tags` | tag (unique لكل منتج) | مرادفات بحث يدوية لاحقًا عبر جدول مرادفات بحث |

### C. المخزون

| الجدول | الأعمدة الجوهرية | قيود خاصة |
|---|---|---|
| `inventory` | variant_id (unique)، quantity_on_hand int، quantity_reserved int، reorder_point int | CHECK: الكميات ≥ 0 والمتاح = on_hand − reserved ≥ 0 |
| `inventory_movements` | variant_id، type (purchase/reservation/release/sale/return/adjustment)، quantity_delta، reference_type+id، balance_after | إلحاقي؛ كل حركة بسبب ومرجع |
| `stock_reservations` | variant_id، order_id (nullable)، cart_session، quantity، status، expires_at | حجز مؤقت بمهلة؛ تحرير تلقائي عند الانتهاء |
| `suppliers` | name، contact، lead_time_days | مرحلة لاحقة (D-13) |
| `purchase_orders` + `purchase_order_items` | طلب توريد وحالاته وسطوره | مرحلة لاحقة؛ حركات إدخال موثقة عند الاستلام |

### D. سلة التسوق والمفضلة

| الجدول | الأعمدة الجوهرية | قيود خاصة |
|---|---|---|
| `carts` | user_id (nullable للزائر)، session_key، status، expires_at | سلة نشطة واحدة لكل مالك (قيد جزئي) |
| `cart_items` | cart_id، variant_id، quantity، unit_price_snapshot | unique(cart_id, variant_id)؛ كمية > 0 |
| `wishlists` + `wishlist_items` | قوائم مفضلة وعناصرها | unique يمنع التكرار |

### E. الطلبات

| الجدول | الأعمدة الجوهرية | قيود خاصة |
|---|---|---|
| `orders` | public_id uuid (unique)، user_id (nullable كضيف حسب D-06)، status، subtotal، discount_total، shipping_cost، tax_total، grand_total (كلها numeric)، currency، idempotency_key (unique)، coupon_id، campaign_id، placed_at | مبالغ متسقة بتحقق خدمة؛ حالة من آلة حالات فقط |
| `order_items` | order_id، variant_id، sku_snapshot، name_snapshot، unit_price، quantity، line_total | تجميد كامل وقت الشراء (ADR-008) |
| `order_status_history` | order_id، from_status، to_status، actor_type (user/system/payment/ai)، actor_id، note | إلحاقي؛ مرجع التدقيق |
| `order_addresses` | order_id (unique)، shipping snapshot كامل + billing snapshot | لا مرجعية حية لعناوين المستخدم |
| `returns` + `return_items` | طلب إرجاع وحالة وسبب وسطوره ومبالغه | مسار مالي مستقل بموافقة بشرية (D-12) |

### F. المدفوعات

| الجدول | الأعمدة الجوهرية | قيود خاصة |
|---|---|---|
| `payments` | order_id، provider، provider_payment_id (unique)، status، amount، currency، idempotency_key (unique)، paid_at | الحالة المرجعية من المزود فقط |
| `payment_transactions` | payment_id، type (charge/refund/void)، provider_txn_id (unique)، amount، raw_status، created_at | سجل كل محاولة (بند 5) |
| `refunds` | payment_id، amount، reason، status، approved_by | اعتماد بشري إلزامي |
| `payment_webhook_events` | provider، provider_event_id (unique)، payload_hash، signature_valid، processed_at، result | منع معالجة مكررة؛ رفض المزيف مسجل |

### G. الشحن

| الجدول | الأعمدة الجوهرية | قيود خاصة |
|---|---|---|
| `shipping_methods` | name، zone rules، base_cost numeric، free_above (nullable)، eta_days | قواعد حسب D-04 |
| `shipments` | order_id، method_id، carrier، tracking_number (unique)، status | — |
| `shipment_tracking` + `delivery_events` | أحداث تتبع زمنية من المزود | إلحاقية |

### H. التقييمات

| الجدول | الأعمدة الجوهرية | قيود خاصة |
|---|---|---|
| `product_reviews` | product_id، user_id، order_item_id (nullable)، rating 1–5 (CHECK)، title، body، status (pending/approved/rejected)، is_verified_purchase | تقييم واحد لكل شراء موثّق (قيد جزئي) |
| `review_images` | review_id، storage_key | — |
| `review_votes` | review_id، user_id، vote | unique(review_id,user_id) |

### I. التسويق

| الجدول | الأعمدة الجوهرية | قيود خاصة |
|---|---|---|
| `coupons` | code (unique)، type، value، min_order، usage_limit، per_user_limit، valid_from/to، is_active | تحقق صلاحية خادمي عند الاستخدام |
| `coupon_usage` | coupon_id، order_id (unique)، user_id، discount_amount | مرة واحدة لكل طلب |
| `promotions` | خصومات تلقائية مجدولة على منتجات/تصنيفات | حدود واعتماد (D-07) |
| `marketing_campaigns` | قناة، جمهور مستهدف، محتوى، جدول، حالة | إرسال بموافقة فقط (D-18) |
| `customer_campaigns` | ربط استهداف ونتائج (أُرسل/فُتح/تحول) | أساس قياس الحملات |

### J. الذكاء الاصطناعي والتحليلات

| الجدول | الأعمدة الجوهرية | قيود خاصة |
|---|---|---|
| `user_events` | event_type، user_id (nullable)، session_key، entity_type+id، payload jsonb منقّى، occurred_at | إلحاقي؛ بلا PII زائدة؛ أساس التوصيات |
| `search_events` | query، results_count، clicked_product_id، filters jsonb | أساس تحسين البحث والمرادفات |
| `product_interactions` | جدول مشتق مجمّع (مشاهدات/إضافات/شراء لكل متغير وفترة) | يُبنى دوريًا من الأحداث — ليس مصدر حقيقة |
| `recommendation_logs` | user/session، نوع التوصية، عناصر معروضة ومنقورة | قياس جودة التوصيات |
| `customer_segments` | تعريف شريحة وقواعدها وعضوية مشتقة | RFM/CLV لاحقًا كجداول مشتقة |
| `sales_forecasts` + `inventory_forecasts` | نموذج، أفق، قيمة متوقعة، فترة ثقة، created_at | اقتراحات لا كتابات نواة |
| `model_versions` | نموذج، إصدار، بيانات تدريب، مقاييس، حالة (candidate/active/suspended) | تفعيل ببوابة قبول |
| `model_predictions` | model_version، entity، prediction، confidence، features_ref، human_decision | سجل قرارات SEC-AI-07 |
| `ai_conversations` + `ai_feedback` | جلسات مساعد منقّاة ورضا المستخدم | بلا بيانات سرية؛ أدوات مقيدة بالجلسة |
| `fraud_assessments` | طلب، درجة خطر، إشارات، قرار بشري | تنبيه/اقتراح فقط |

### جداول حوكمة مضافة (من وثائق الأسس)

| الجدول | الغرض |
|---|---|
| `outbox_events` | أحداث موثوقة داخل المعاملة (ADR-004) |
| `idempotency_keys` | منع تكرار الطلب والدفع (SEC-DB-04) |
| `audit_logs` | سجل تدقيق إلحاقي لكل عملية حساسة |
| `product_embeddings` (لاحقًا) | متجهات pgvector للمنتجات والصور — تُنشأ مع مرحلة البحث الدلالي فقط |

## 4. شرح أنواع البيانات (مختصر ملزم)

| النوع | الاستخدام |
|---|---|
| `bigint GENERATED ALWAYS AS IDENTITY` | مفاتيح داخلية متزايدة |
| `uuid` | معرّفات خارجية (طلبات/دفعات/جلسات مساعد) |
| `citext` | البريد الإلكتروني (عدم حساسية حالة) |
| `numeric(12,2)` | كل الأموال والأسعار والتكاليف |
| `numeric(10,3)` | الأوزان والمقاييس الفيزيائية |
| `integer` | كميات وتقييمات وترتيب |
| `timestamptz` | كل الأوقات (UTC تخزينًا) |
| `text` | نصوص حرة طويلة (أوصاف ومراجعات) |
| `varchar(n)` | رموز محدودة (SKU، أكواد، حالات قصيرة حيث تناسب) |
| `jsonb` | سمات متغيرات وحمولات أحداث منقّاة — بلا أسرار وبلا بيانات دفع |
| `boolean` | أعلام حالة |
| `vector(n)` (pgvector) | تضمينات البحث الدلالي لاحقًا |

## 5. قيود سلامة البيانات

- **FKs** على كل العلاقات مع سياسات حذف: `RESTRICT` للمالية والطلبات، `CASCADE` المحدود لعناصر تابعة صرفة (سطور طلب عند حذف طلب غير نهائي — يُمنع عمليًا عبر الأرشفة).
- **Unique:** بريد المستخدم، SKU، Slug، مفتاحا عدم التكرار، معرفات المزود، أكواد الكوبونات، أحداث Webhook، استخدام كوبون لكل طلب.
- **CHECK:** أسعار وكميات ومبالغ ≥ 0، تقييم 1–5، مخزون متاح ≥ 0، تواريخ صلاحية متسقة.
- **جزئية (Partial):** عنوان افتراضي واحد، سلة نشطة واحدة، صورة أساسية واحدة، تقييم موثّق واحد لكل شراء.
- **Not Null** على كل حقل لازم للعملية؛ القيم الافتراضية موثقة في قاموس البيانات التفصيلي عند التنفيذ.

## 6. استراتيجية الفهارس

| النمط | أمثلة |
|---|---|
| B-tree مفرد | FKs الأكثر استعلامًا، حالات الطلب، تواريخ الإنشاء |
| مركب | (product_id, status)، (user_id, placed_at)، (variant_id, occurred_at) |
| جزئي | المنتجات النشطة فقط، الجلسات غير المنتهية، الحجوزات النشطة |
| نصي | بحث نصي عربي بتركيبة مناسبة (tsvector) عند الإطلاق الأول |
| متجهي (لاحقًا) | فهرس HNSW/IVFFlat على `product_embeddings` مع قياس زمن/جودة |

قاعدة: كل فهرس بمبرر استعلامي مقاس؛ الفهارس الزائدة عبء كتابة يُراجَع دوريًا بحذف غير المستخدم.

## 7. استراتيجية المعاملات (بند 5 من الجزء 04)

| العملية | المعاملة الذرية | الحماية من التزامن |
|---|---|---|
| إنشاء طلب | حجز مخزون + إنشاء طلب وسطوره وعناوينه المجمّدة + خصم كوبون + Outbox | قفل صفوف مخزون `SELECT … FOR UPDATE` بترتيب ثابت لمنع Deadlock |
| تأكيد دفع | تحديث دفعة وطلب وسجل معاملة من Webhook موقّع واحد | Idempotency + Unique معرف المزود |
| إلغاء/إرجاع | عكس حجز أو إعادة مخزون بحركة موثقة | قفل صفوف + آلة حالات |
| حركة مخزون يدوية | تعديل كمية + حركة إلحاقية برصيد بعد الحركة | مسؤول مخزون فقط + تدقيق |
| إعادة محاولة آمنة | قراءة نتيجة أول تنفيذ عند تكرار المفتاح | لا أثر ثانٍ أبدًا |

## 8. استراتيجية النسخ الاحتياطي والاستعادة

وفق وثيقة منع الأعطال: نسخ مجدولة مشفرة (قاعدة + ملفات + إعدادات) بنسخة خارج الخادم، احتفاظ يومي/شهري، أرشيف WAL للاستعادة بنقطة زمنية (PITR)، وتجربة استعادة ربع سنوية موثقة كشرط نشر. القيم المقترحة للاعتماد: RPO ‏15 دقيقة للطلبات والمدفوعات و24 ساعة للملفات، RTO ساعتان للخدمة الأساسية و24 ساعة للكاملة (D-16).

## 9. استراتيجية حماية البيانات

- اتصالات مشفرة TLS داخليًا وخارجيًا؛ حساب تطبيق بأقل صلاحيات (لا DDL في الإنتاج التشغيلي).
- الأسرار خارج قاعدة البيانات في مدير أسرار/متغيرات بيئة (SEC-APP-13).
- جداول حساسة (مدفوعات، جلسات، تدقيق) بصلاحيات قراءة مقيدة بالأدوار.
- بيانات تدريب مجهولة الهوية عند الإمكان؛ تنقية PII قبل أي نموذج خارجي.
- سياسة احتفاظ: أحداث سلوك وطلبات وسجلات تدقيق بمدد معتمدة (D-17) ثم أرشفة/حذف موثق.

## 10. خط بيانات الذكاء الاصطناعي (AI Data Pipeline)

```mermaid
flowchart LR
    Core["النواة التجارية"] --> Coll["Data Collection<br/>user_events + search_events"]
    Coll --> Val["Data Validation<br/>قواعد جودة القسم 11"]
    Val --> Clean["Data Cleaning<br/>تنقية + إخفاء هوية"]
    Clean --> Feat["Feature Engineering<br/>product_interactions + RFM"]
    Feat --> Store["Feature Storage<br/>جداول مشتقة"]
    Store --> Train["Training Datasets<br/>تقسيم زمني صارم"]
    Train --> EvalD["Model Evaluation Data<br/>مجموعات منفصلة"]
    EvalD --> Pred["Prediction Data<br/>model_predictions"]
    Pred --> Mon["مراقبة انحراف وجودة"]
    Mon -.->|إعادة تدريب| Train
```

قواعد صارمة: تقسيم زمني (لا عشوائي) لبيانات التنبؤ لمنع تسريب المستقبل، منع Data Leakage بفصل الخصائص عن الهدف زمنيًا، احترام موافقات العملاء، وبوابة جودة تمنع مرور بيانات غير صالحة للنماذج.

## 11. قواعد جودة البيانات وتقاريرها

| الفحص | الكشف | الإجراء |
|---|---|---|
| قيم مفقودة | NOT NULL + تقارير اكتمال دورية | حجر السجلات الناقصة عن خط الأنابيب |
| تكرار | قيود Unique + فحوص مجمّعة | دمج/حذف موثق قبل التدريب |
| قيم غير صالحة | CHECK + تحقق خدمة | رفض عند المصدر وتنبيه |
| علاقات غير متسقة | FKs + فحوص سلامة دورية | إيقاف معالجة وحادث بيانات |
| تغيرات غير متوقعة/حجم شاذ | مراقبة أحجام يومية وعتبات | تنبيه SRE وتحقيق |
| انحراف بيانات (Drift) | مقارنة توزيعات الخصائص دوريًا | إعادة تقييم/تدريب أو إيقاف نموذج |

## 12. سياسة حذف البيانات والاحتفاظ

- **Soft Delete** للمنتجات والتصنيفات والمستخدمين المعطّلين وحملات التسويق (أرشفة قابلة للاسترجاع بصلاحية مدير نظام).
- **ممنوع الحذف الصلب** من: الطلبات وسطورها، المدفوعات والمعاملات والاستردادات، حركات المخزون، سجل التدقيق، أحداث Webhook، سجل حالات الطلب.
- حذف بيانات عميل بناءً على طلبه/سياسة احتفاظ: إخفاء هوية (Anonymization) للسجلات التاريخية المالية مع بقاء المبالغ، وحذف فعلي للبيانات غير الملزمة قانونيًا — بموافقة ومدير نظام وتدقيق.
- مدد الاحتفاظ الرقمية تُعتمد مع D-17 وتُفرض بمهام مجدولة مدققة.

## 13. استراتيجية الترحيل (Migration)

نمط Expand–Contract: إضافة متوافقة ← نقل بيانات ← تفعيل ← إزالة القديم في ترحيل لاحق. كل ترحيل مراجَع من مهندس ثانٍ، قابل للتراجع، ومسبوق بنسخة احتياطية في الإنتاج. ترحيلات مدمّرة محظورة دون موافقة صريحة (وثيقة سير العمل).

## 14. تدقيقات هندسية على قائمة الجزء 04

| الملاحظة | القرار |
|---|---|
| `user_sessions` في قاعدة البيانات بينما Redis للجلسات | الجلسات الحية في Redis؛ جدول DB اختياري كسجل تدقيق دخول فقط عند الحاجة — يُحسم عند تنفيذ المصادقة ولا يُبنى جدولان للحقيقة |
| `inventory` اسم مفرد لجدول كميات لكل متغير | يُبقى مع Unique على variant_id (صف واحد لكل متغير) |
| غياب جداول الضرائب/الفواتير | تُضاف مع قرار D-17 كجداول `tax_records`/`invoices` قبل التصميم النهائي |
| غياب جدول موافقات التسويق الصريح | `customer_campaigns` + حقل موافقة في الملف الشخصي وسجل موافقات مستقل يُضاف مع D-18 |
| جداول الموردين والتوريد في الإصدار الأول | تصميمها هنا كامل، لكن بناؤها مرحلة لاحقة (D-13) — التصميم لا يعني البناء الفوري |
| `product_embeddings` غير مذكورة | تُضاف لاحقًا مع مرحلة البحث الدلالي (pgvector) ولا تُنشأ فارغة الآن |
| جداول حوكمة (Outbox/Idempotency/Audit) غير مذكورة | مضافة لأنها شرط أمني/موثوقي معتمد (وثائق 00 و01) |

## 15. تحليل المخاطر (وقاية/كشف/تعافٍ)

| الخطر | الوقاية | الكشف | التعافي |
|---|---|---|---|
| تلف بيانات | معاملات + CHECK/FK + نسخ PITR | فحوص سلامة دورية | استعادة بنقطة زمنية قبل التلف |
| فقدان سجلات | إلحاقية Append-Only للسجلات | فجوات تسلسل/حجم شاذ | Outbox يعيد النشر؛ استعادة نسخ |
| تكرار معاملات | Unique + Idempotency Keys | تنبيه تكرار مفتاح | قراءة نتيجة أول تنفيذ |
| Deadlocks | ترتيب قفل ثابت ومعاملات قصيرة | مراقبة أقفال PostgreSQL | إعادة محاولة آمنة للمحمية فقط |
| Race Conditions | قفل صفوف مخزون وحجوزات بمهلة | فحص متاح سالب (مستحيل بقيود) | تحرير حجز وتعويض موثق |
| بطء استعلامات | فهارس وترقيم وكاش | سجل استعلامات بطيئة | إعادة فهرسة/توسيع ضمن خطة الأداء |
| فشل Migrations | Expand–Contract + مراجعة + تراجع | بيئة Staging قبل الإنتاج | تراجع فوري للإصدار السابق |
| امتلاء تخزين | تنبيهات عتبات وسياسة احتفاظ | مراقبة قرص وحجم جداول | أرشفة وحذف احتفاظ موثق |
| فشل نسخ احتياطي | مراقبة نجاح كل نسخة وتنبيه فوري | تقرير نسخ يومي | إعادة نسخ يدوية وتحقيق سبب |
| تسريب بيانات | أقل صلاحيات وتنقية وسجلات آمنة | تدقيق وصول وتنبيهات شاذة | احتواء وتدوير أسرار واستعادة موثوقة |
| عدم اتساق مخزون/طلبات | مصدر حقيقة واحد (حركات) + Snapshot طلبات | مطابقة دورية مخزون/حركات/طلبات | تصحيح بحركة موثقة لا تعديل صامت |

## 16. خطة الاختبارات

| النوع | النطاق |
|---|---|
| قيود السلامة | اختبارات Unique/CHECK/FK/جزئية لكل جدول حساس |
| معاملات وتزامن | بيع فوق مخزون، حجز متزامن، تكرار طلب/دفع متزامن، ترتيب أقفال |
| سلامة مالية | تجميد أسعار، مطابقة دفعات، استرداد، Webhook مزيف/مكرر |
| ترحيلات | ترحيل وتراجع على نسخة بيانات اختبار واقعية الحجم |
| نسخ واستعادة | تجربة PITR مقاسة زمنيًا وسلامة قبل كل إطلاق رئيسي |
| جودة بيانات | حقن قيم مفقودة/مكررة/شاذة وإثبات حجرها عن خط الأنابيب |
| أداء | استعلامات حرجة ببيانات بحجم متوقع مضاعف وقياس فعلي |

## الخطوة التالية

هذه الوثيقة بانتظار مراجعتك واعتمادك الصريح (مع قرارات D-13 وD-16 وD-17 وD-18 المؤثرة في المدد والجداول المالية). بعد الاعتماد تُفتح مرحلة هيكل المشروع والمنصة، وتتحول هذه الوثيقة إلى ترحيلات Django مراجعة خطوة بخطوة. لا يُنشأ أي جدول قبل ذلك.
