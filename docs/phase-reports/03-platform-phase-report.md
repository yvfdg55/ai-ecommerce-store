# تقرير مرحلة المنصة — هيكل المشروع والمنصة (المرحلة ٣)

| البند | القيمة |
|---|---|
| الهدف | إقلاع Django آمن بأدنى نموذجَي هوية/أدوار، خدمات نواة (Outbox/عدم تكرار/تدقيق)، CI وDocker — دون منطق تجاري |
| التاريخ | 2026-12-28 |
| الحالة | مكتملة ومُختبَرة محليًا (SQLite/LocMem/Eager) |

## 1. الوظائف المنجزة

- إعدادات Django مركزية: أسرار من البيئة فقط مع رفض غياب المفتاح خارج وضع التطوير/الاختبار، اختيار قاعدة بيانات موحد الأولوية (محلي SQLite ثم DATABASE_URL ثم POSTGRES_*)، كاش LocMem وCelery فوري في الوضع المحلي فقط.
- تطبيق `core`: نماذج Outbox وIdempotency وAuditLog وTimeStamped/SoftDelete، خدمات `emit_outbox`/`audit`/`get_or_create_idempotent`، معالج أخطاء آمن، مهام نشر Outbox بإعادة محدودة، نقطة صحة جاهزية، صلاحيات أدوار عبر UserRole.
- تطبيق `accounts` الأدنى: User مخصص بالبريد (Argon2 عبر الإعدادات)، Role، UserRole بقيد نشط فريد جزئي، Address بقيد عنوان افتراضي واحد. بلا مسارات HTTP بعد (مرحلة الحسابات الكاملة لاحقًا).
- CI (GitHub Actions): فحص Django + Ruff + pytest. Docker: Dockerfile وCompose (Postgres/Redis/Web/Worker) بصحة بنيوية مُتحقق منها — Docker غير متاح في هذه البيئة فلم يُبنَ.

## 2. الملفات الجديدة

| المسار | الغرض |
|---|---|
| backend/config/{settings,urls,celery,wsgi,asgi}.py, backend/manage.py | إقلاع المشروع |
| backend/apps/core/{models,services,exceptions,permissions,tasks,urls,views,apps}.py | النواة المشتركة |
| backend/apps/accounts/{models,apps,urls}.py | هوية وأدوار دنيا |
| backend/apps/core/tests/test_core.py | ١٠ اختبارات |
| backend/pytest.ini, backend/pyproject.toml, backend/Dockerfile, backend/.dockerignore | أدوات وبناء |
| .github/workflows/ci.yml, infra/docker-compose.yml, .env.example, backend-requirements.txt | CI وبنية ومتطلبات مثبتة |
| هياكل فارغة لبقية التطبيقات (catalog..adminops, ai_engine, integrations, frontend/) | حدود وحدات فقط، بلا منطق |

## 3. الملفات المعدلة

| المسار | التعديل |
|---|---|
| backend/config/settings.py | حارس مفتاح إنتاجي، توحيد منطق SQLite، إصلاح formatter السجلات |
| backend/config/urls.py | مسارات فارغة آمنة للوحدات غير المنفذة بدل استيراد مكسور |
| backend/apps/core/permissions.py | فحص الدور عبر UserRole بدل علاقة غير موجودة |
| .gitignore | تجاهل db.sqlite3 والوسائط |

## 4. الاختبارات المنفذة ونتائجها

| الأمر | النتيجة الفعلية |
|---|---|
| `pip check` | No broken requirements found |
| `manage.py check` (USE_SQLITE=1) | System check identified no issues |
| `ruff check apps config` | All checks passed |
| `pytest -q` | ١٠ ناجحة (صحة، Outbox بلا/مع مستهلك، Idempotency وتعارضه، تدقيق، أدوار نشطة/ملغاة، دور غير نشط، تجزئة كلمة المرور) |
| غياب DJANGO_SECRET_KEY خارج التطوير | RuntimeError متوقع (مُتحقق فعليًا) |
| `makemigrations --dry-run --check` | No changes detected (لا migrations منشأة بعد — تُولَّد في مرحلة الحسابات) |
| YAML (ci/compose) | صالح بنيويًا عبر PyYAML |

ما لم يُختبر: بناء Docker وتشغيل Postgres/Redis فعليًا (لا Docker في البيئة)، ومسارات HTTP للحسابات (خارج نطاق هذه المرحلة).

## 5. الأخطاء المكتشفة

| الخطأ | الحالة |
|---|---|
| روابط urls تشير لوحدات غير موجودة | أُصلح بمسارات فارغة آمنة |
| `user.roles` علاقة غير موجودة في فحص الأدوار | أُصلح عبر UserRole |
| مفتاح افتراضي مقبول ضمنيًا في الإنتاج | أُصلح بحارس صريح + اختبار فعلي |
| formatter سجلات بمسار pythonjsonlogger غير المثبت | أُصلح إلى Formatter قياسي |
| منطق DATABASE_URL يسبق SQLite في الاختبارات | أُصلح بتوحيد الشرط `_USE_LOCAL_SQLITE` |
| فشل أول لاختبار حارس المفتاح بسبب غياب DJANGO_SETTINGS_MODULE في أمر التحقق اليدوي | خطأ في أمر التحقق لا في الكود؛ أُعيد بالمتغير الصريح ونجح الرفض المتوقع |
| فحص أسرار السكربت التقط مراجع بيئة آمنة وثابت كلمة مرور اختبار (إيجابي كاذب) | أُصلح: كلمة مرور الاختبار من البيئة، وCompose بلا قيمة افتراضية، ونمط السكربت يحسّن لالتقاط القيم الحرفية فقط |

## 6. المخاطر المتبقية

| الخطر | التصنيف | الأثر |
|---|---|---|
| لم تُبنَ صورة Docker ولم يُختبر Postgres | Medium | قد تظهر مشاكل إقلاع عند أول استخدام فعلي لـCompose — تُعالج في مرحلة الحسابات/التصليب |
| لا migrations بعد | Medium | قاعدة SQLite الاختبارية تُبنى من النماذج؛ الإنتاج يحتاج migrations مُراجعة قبل أي ترحيل |
| بقية التطبيقات هياكل فارغة بلا urls.py | Low | مساراتها فارغة آمنة؛ كل تطبيق يُبنى في مرحلته |

## 7. التحسينات المطلوبة

- توليد ومراجعة migrations للنواة والحسابات في المرحلة التالية قبل أي استخدام إنتاجي (أولوية عالية).
- اختبار Compose فعلي عند توفر Docker (متوسطة).
- سجلّات JSON حقيقية عبر مكتبة مثبتة عند الحاجة (منخفضة).

## 8. قرار الجاهزية

**جاهز بشرط** — المنصة تعمل ومُختبَرة محليًا. الشرط: موافقة المستخدم الصريحة قبل فتح مرحلة الحسابات والصلاحيات الكاملة، وتوليد migrations في تلك المرحلة قبل أي اعتماد إنتاجي. القرار النهائي للمستخدم.
