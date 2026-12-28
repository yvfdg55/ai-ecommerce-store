# حالة تنفيذ الأكواد — تُحدَّث مع كل مرحلة

- Repo: https://github.com/yvfdg55/ai-ecommerce-store (خاص)، الفرع main
- آخر لجان مرفوعة ومُتحقق منها: phase-3 df0583b (منصة)، phase-4 ce8ab67 (حسابات 21 اختبارًا)، phase-5 c66f143 (كتالوج/مخزون 31)، phase-6 25186ec (سلة/طلبات 40)، phase-7 fb86b38 (مدفوعات 48 اختبارًا)، phase-8 (وحدات مساندة 67 اختبارًا — هذه اللجنة)
- بيئة: .venv بـDjango 5.1.15/DRF/Celery/Redis client/psycopg/pytest/factory/argon2/ruff/Pillow؛ backend-requirements.txt في الجذر مُجمّع من pip freeze
- إعدادات: AUTH_USER_MODEL=accounts.User؛ شرط _USE_LOCAL_SQLITE يوحد SQLite+LocMem+Eager+تخفيف throttle الاختبار فقط؛ مفتاح الإنتاج مطلوب خارج التطوير/الاختبار
- مكتمل: core (Outbox/Idempotency/Audit/health/permissions عبر UserRole)، accounts كامل (تسجيل/دخول بقفل/refresh دوّار/عناوين/أدوار مدير)، catalog+inventory (SKU/حركات إلحاقية/حجز ذرّي)، cart+orders (إنشاء ذرّي+عدم تكرار+آلة حالات)، payments (محول Mock في integrations/payments.py + Webhook HMAC + استرداد مالي)، CI + Docker/Compose (YAML مُتحقق، Docker غير متاح للبناء)
- مكتمل في phase-8: الوحدات المساندة الست — shipping (تسعير مناطق/شحن مجاني/تتبع مالك)، reviews (شراء موثّق/إشراف/بلا بريد عميل)، notifications (قوالب safe_substitute/بريد موثّق)، marketing (كوبونات خادمية بسقف وحدود/حملات مسودة)، analytics (أحداث منقّاة/بصمة بحث/تقارير مالية)، adminops (صحة تفصيلية/تدقيق قراءة فقط/صندوق صادر)؛ migrations أولية لكل تطبيق له نماذج؛ 19 اختبارًا جديدًا
- متبقٍّ: ai_engine (توصيات/بحث دلالي/مساعد بضوابط المستوى 0-3 + سجل قرارات)، frontend React TS (هيكل المستخدم في docs)، اختبارات أعطال/تصليب، تجربة Docker/Postgres فعلية عند التوفر
- دروس مُتحقق منها: فحص وجود Webhook مسبقًا بدل التقاط IntegrityError داخل atomic؛ تقديم فحص عدم التكرار على فراغ السلة؛ ruff format+check قبل pytest دائمًا؛ استثناء migrations في pyproject؛ تعويض موضوع القالب والمتن معًا بأمان؛ لا PII في الاستجابات العامة
- قرارات D-01..D-18 معلقة؛ الافتراضات الموثقة: بائع واحد، منتجات مادية، مزود دفع تجريبي خلف محول، شحن يدوي، SQLite اختبار/Postgres إنتاج
- تقارير المراحل في docs/phase-reports/03..08
- مهمة مهارة /skill-creator مطلوبة من المستخدم سابقًا ولم تُسلَّم بعد — بعد اكتمال الأكواد
