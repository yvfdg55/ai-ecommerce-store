# حالة تنفيذ الأكواد — تُحدَّث مع كل مرحلة

- Repo: https://github.com/yvfdg55/ai-ecommerce-store (خاص)، الفرع main
- آخر لجان مرفوعة ومُتحقق منها: phase-3 df0583b (منصة)، phase-4 ce8ab67 (حسابات 21 اختبارًا)، phase-5 c66f143 (كتالوج/مخزون 31)، phase-6 25186ec (سلة/طلبات 40)، phase-7 fb86b38 (مدفوعات 48 اختبارًا)، phase-8 04ba701 (وحدات مساندة 67 اختبارًا)، phase-9 (ذكاء اصطناعي 81 اختبارًا — هذه اللجنة)
- بيئة: .venv بـDjango 5.1.15/DRF/Celery/Redis client/psycopg/pytest/factory/argon2/ruff/Pillow؛ backend-requirements.txt في الجذر مُجمّع من pip freeze
- إعدادات: AUTH_USER_MODEL=accounts.User؛ شرط _USE_LOCAL_SQLITE يوحد SQLite+LocMem+Eager+تخفيف throttle الاختبار فقط؛ مفتاح الإنتاج مطلوب خارج التطوير/الاختبار
- مكتمل: core، accounts، catalog+inventory، cart+orders، payments (محول Mock + Webhook HMAC)، CI + Docker/Compose (YAML مُتحقق، Docker غير متاح للبناء)
- مكتمل في phase-8: الوحدات المساندة الست (shipping, reviews, notifications, marketing, analytics, adminops)
- مكتمل في phase-9: ai_engine الدرجة 1 القواعدية — توصيات وبحث ذكي ومساعد RAG مقيد بالمصادر (محول Mock في integrations/ai_providers)، مشاعر وRFM وتنبؤ مبيعات/مخزون وإشارة احتيال قواعدية، سجل قرارات SEC-AI-07، مسودات مستوى 1 بمراجعة بشرية، مفتاح إيقاف لكل مهمة، منع مستوى 3 بقيد قاعدة بيانات + رفض كودي، سقوط آمن للبدائل القواعدية؛ 14 اختبارًا جديدًا
- متبقٍّ: frontend React TS (هيكل المستخدم في docs)، اختبارات أعطال/تصليب، تجربة Docker/Postgres فعلية عند التوفر، ربط مزود LLM حقيقي عند اعتماد D-10
- دروس مُتحقق منها: فحص وجود Webhook مسبقًا؛ ruff قبل pytest؛ لا PII في الاستجابات العامة؛ تعويض القوالب آمنًا؛ تطبيع عربي بسيط (أل التعريف) في استرجاع المساعد؛ توحيد أسماء معاملات الخدمات والعروض يمنع 500
- قرارات D-01..D-18 معلقة؛ الافتراضات الموثقة: بائع واحد، منتجات مادية، مزود دفع تجريبي خلف محول، شحن يدوي، SQLite اختبار/Postgres إنتاج
- تقارير المراحل في docs/phase-reports/03..09
- مهمة مهارة /skill-creator مطلوبة من المستخدم سابقًا ولم تُسلَّم بعد — بعد اكتمال الأكواد
