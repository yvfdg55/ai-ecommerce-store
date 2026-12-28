# واجهة المتجر الذكي — AI E-Commerce Platform (مرحلة 10)

واجهة React + TypeScript صارم مبنية وفق `docs/11-frontend-architecture.md`.
المبدأ الجامع: الواجهة تعرض وتتفاعل وتتحقق شكليًا أوليًا فقط — **كل قرار
تجاري أو مالي أو صلاحيتي خادمي**، ولا تثق الواجهة بأي قيمة معروضة عند
تنفيذ عملية حساسة.

## التقنيات

| التقنية | الدور |
|---|---|
| React 18 + TypeScript (strict كامل، بلا `any`) | الواجهة الأساسية |
| Vite 6 | بناء وتطوير + Code Splitting حسب المسارات |
| React Router 6 | التوجيه (عام/عميل/شراء/إدارة Lazy) |
| TanStack Query 5 | حالة الخادم الوحيدة المصدر |
| React Hook Form + Zod | نماذج وتحقق شكلي أولي (الخادمي ملزم دائمًا) |
| Tailwind CSS 3 | نظام تصميم بـ Tokens مركزية فقط |
| Zustand 5 | حالة جلسة العميل فقط (توكنات + مستخدم حالي) |

## التشغيل

```bash
npm install
cp .env.example .env   # VITE_API_BASE_URL=http://localhost:8000
npm run dev            # http://localhost:5173 (مطابق CORS الافتراضي)
```

أوامر التحقق:

```bash
npm run typecheck   # tsc --noEmit صارم
npm run lint        # eslint typed صارم (بلا any، بلا promises عائمة)
npm test            # vitest + React Testing Library
npm run build       # typecheck + بناء إنتاجي (dist/)
```

## البنية (وفق هيكل المالك المعتمد)

```text
frontend/
├── src/
│   ├── app/router/          # مسارات عامة/عميل/شراء/إدارة
│   ├── app/providers/       # QueryClient + Locale + Bootstrap الجلسة
│   ├── components/common/   # حالات Loading/Empty/Error موحدة، أزرار، شارات
│   ├── components/layout/   # Header (بحث/سلة/حساب/لغة) + Footer
│   ├── components/products/ # ProductCard (سعر/توفر خادميان فقط)
│   ├── components/forms/    # AddressForm (RHF+Zod)
│   ├── features/
│   │   ├── authentication/  # دخول/تسجيل + RequireAuth
│   │   ├── catalog/         # رئيسية/قائمة/تفاصيل/تقييمات
│   │   ├── search/          # بحث ذكي مع سقوط آمن للتقليدي
│   │   ├── cart/            # سلة خادمية وتعديل كمية
│   │   ├── checkout/        # طلب + دفع بـ Idempotency، بلا نجاح بصري كاذب
│   │   ├── orders/          # طلباتي/تفاصيل/شحن/سجل/استرداد + حسابي/إشعارات
│   │   ├── recommendations/ # (مدمجة في الكتالوج عبر ai/recommendations)
│   │   └── ai-assistant/    # مساعد مقيد بالمصادر مع شارة grounded
│   ├── admin/               # لوحة إدارة Lazy (حزمة منفصلة)
│   ├── hooks/               # useDebouncedValue
│   ├── services/            # http.ts عميل مركزي + api.ts خدمات مجالات
│   ├── store/               # جلسة Zustand (sessionStorage)
│   ├── types/               # أنواع مطابقة لمسلسلات الخلفية حرفيًا
│   ├── i18n/                # عربية/إنجليزية + RTL/LTR + Intl
│   ├── styles/              # Tailwind + أساسيات WCAG
│   └── tests/               # Vitest (http/session/format/components)
├── public/
├── package.json
└── README.md
```

## ضوابط ملزمة منفذة

- **لا أسرار في الواجهة**: عنوان API من `VITE_API_BASE_URL` فقط؛ التوكنات في
  `sessionStorage` وتُمسح عند الخروج أو رفض الجلسة (401).
- **لا منطق تجاري محلي**: الأسعار والمجاميع والتوفر وحالة الدفع تُقرأ من
  الخادم في كل مرة؛ التنسيق عبر Intl للعرض فقط.
- **Idempotency**: إنشاء الطلب وبدء الدفع بمفتاح ثابت لكل محاولة مستخدم —
  إعادة الإرسال آمنة ولا تكرر العملية. لا إعادة محاولة تلقائية للكتابة.
- **لا نجاح بصري قبل تأكيد خادمي** (SEC-PAY-06): حالات الدفع غير المحسومة
  تظهر كما هي مع متابعة الطلب.
- **مساعد مقيد**: شارة `grounded` صريحة مع كل إجابة، ولا أزرار شراء/دفع من
  مخرجات النموذج أبدًا (SEC-AI-03).
- **بحث ذكي متعطل = سقوط فوري** للتقليدي بنفس الصفحة مع إشعار (وثيقة 10).
- **صلاحيات**: الواجهة تخفي أقسام الإدارة بصريًا حسب `roles` فقط — الخادم
  يقرر دائمًا (403 يظهر برسالة صريحة).
- **حالات إلزامية**: Loading/Empty/Error/Timeout/Unauthorized لكل بيانات
  خارجية، مع إعادة محاولة آمنة للقراءة فقط (تراجع أُسّي + Jitter).
- **إتاحة**: HTML دلالي، تنقل لوحة مفاتيح، أهداف لمس ≥44px، تباين AA،
  `prefers-reduced-motion`، وخصائص منطقية (start/end) لانعكاس RTL/LTR.
