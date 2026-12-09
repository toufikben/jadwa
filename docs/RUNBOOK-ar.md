# دليل التشغيل — Jadwa (Build & Device)

## 1) البناء عبر GitHub Actions (لا بناء محلي)

سير العمل: `.github/workflows/jadwa-apk.yml` — يعمل عند:
- `workflow_dispatch` (يدوي)، أو
- دفع إلى `main` يمسّ `apps/mobile/**` أو ملف السير نفسه.

الوظائف:
| Job | ماذا يفعل |
| --- | --- |
| `build-apk` | `flutter analyze` + `flutter test` + `flutter build apk --release` + رفع الـ APK |
| `emulator-test` | تشغيل رحلة كاملة على محاكي Android API 34 + 4 لقطات من داخل الرحلة |
| `web-chrome` | رحلة كاملة على Chrome عبر DevTools Protocol + بناء web + لقطة headless |

ملاحظة عملية على سكربت المحاكي: كل سطر في `script:` يُنفَّذ في صدفة
مستقلة — **لا تتشارك المتغيرات بين الأسطر**. أي أمر يحتاج متغيراً من سطر آخر
يجب دمجه بسطر واحد بـ `&&`. ولهذا السبب يُمرَّر مسار `adb` كاملاً في كل سطر.

**اللقطات على المحاكي:** تُلتقط من داخل الرحلة عبر `takeScreenshot` في
`integration_test/app_test.dart`، ويحفظها السائق في `screenshots/` ثم تُرفع
كـ artifact `emulator-evidence`. شرط Android: استدعاء
`convertFlutterSurfaceToImage()` أولاً، وإلا يفشل `takeScreenshot` برسالة
`Bad state: Call convertFlutterSurfaceToImage() before taking a screenshot`.
لا تُستخدم `adb exec-out screencap` هنا: بعد انتهاء `flutter drive` يُغلق
التطبيق فتُظهر اللقطة شاشة launcher بدل الواجهة.

آخر حالة موثقة (2026-12-09، run `48363052286`): `build-apk` ✅، `web-chrome` ✅،
`emulator-test` ✅ — 7 رحلات تكاملية على المحاكي والويب معاً (قالب×3، فارغ،
منهجية، تحقق إدخال + مساعدة حقل، قاعدة HT+IBS، استمرارية، جدول سداد، معاينة PDF) + اختبارات وحدوية
(`real_cases_test.dart` لحالتين حقيقيتين موثّقتين، `validation_test.dart`، `project_store_test.dart`).
التفصيل الكامل وسجل الرقابة: `docs/VALIDATION-ar.md`.

تشغيل يدوي:

```bash
gh workflow run jadwa-apk.yml --ref main
gh run list --limit 3
gh run watch <run-id> --exit-status
```

تنزيل الـ APK:

```bash
gh run download <run-id> -n jadwa-release-apk -D ./out-apk
```

## 2) إصدار Flutter

مثبّت على `3.47.5` في `env.FLUTTER_VERSION` داخل السير، ليطابق
التوليفة المُتحقَّق منها محلياً. لا ترفعه دون إعادة تشغيل `flutter analyze`
و`flutter test` محلياً: الإصدارات الأحدث (مثل 3.50) تُهمل
`package:flutter/material.dart` وتفرض `package:material_ui/material_ui.dart`.

## 3) التثبيت على جهاز حقيقي (مشترك)

**قاعدة الجهاز:** الفاحصون يتشاركون الهاتف. قبل أي تثبيت/تشغيل:

1. تحقّق ألا يوجد تطبيق فاحص آخر في الواجهة:
   ```bash
   adb shell dumpsys activity activities | grep -E 'topResumedActivity'
   ```
   إن ظهر تطبيق غير تطبيقك (`dz.jadwa.jadwa`) فانتظر حتى يُغلق.
2. **لا تقتل** خدمات جلسات أخرى (خصوصاً خدمة الموقع/الترقّب).
3. التثبيت:
   ```bash
   adb install -r out-apk/app-release.apk
   adb shell monkey -p dz.jadwa.jadwa -c android.intent.category.LAUNCHER 1
   ```
4. جمع الأدلة:
   ```bash
   adb shell screencap -p /sdcard/j1.png && adb pull /sdcard/j1.png
   adb logcat -d | findstr /I "jadwa flutter"
   ```
5. **عند الانتهاء أغلق تطبيقك** — هذا التسليم للفاحص التالي:
   ```bash
   adb shell am force-stop dz.jadwa.jadwa
   ```

## 4) التحقق محلياً (مسموح: ليس بناءً)

```bash
cd apps/mobile
flutter pub get
flutter analyze     # صفر ملاحظات
flutter test        # تطابق ذهبي + دخان + تنسيق أرقام + بصمة المصدر
```

بصمة `inputs_hash` التي يعرضها التطبيق تُحسب من «مستند المصدر»
(النصّ الحرفي كما استورد، مع استبدال الحقول المعدَّلة فقط) —
وهي مطابقة لـ `inputs_hash` في ملفات الجولد في `data/golden/`.
اختبار `source_inputs_test.dart` يثبت البصمة النموذجية (bakery/cafe/print)
والتطابق الحرفي للنص.

## 5) إعادة توليد الحالات الذهبية (نادراً)

الذهبي مصدره محرّك Python. أي تغيير في `services/engine` يوجب:

```bash
.venv-fe/Scripts/python -m pytest services/engine/tests -q
.venv-fe/Scripts/python ops/ci/gen_golden.py     # حسب السكربت الفعلي في ops/
```

ثم استخراج قوالب الأمثلة:

```bash
# من جذر feasibility-engine
python - <<'PY'
import json, os
for key, f in {'bakery':'case_bakery_blida.dz.json','cafe':'case_cafe_oran.dz.json','print':'case_print_algiers.dz.json'}.items():
    j = json.load(open(f'data/golden/{f}', encoding='utf-8'))
    json.dump({'inputs': j['inputs']}, open(f'apps/mobile/assets/presets/{key}.json','w',encoding='utf-8'), ensure_ascii=False, indent=2)
PY
```

## 6) النشر على المتجر (لاحقاً)

الـ APK الحالي موقّع بمفتاح debug. للإنتاج:
1. أنشئ keystore واحفظ أسراره في GitHub Secrets.
2. اربطه في `android/app/build.gradle.kts` ضمن `signingConfigs`.
3. فعّل `flutter build appbundle --release` وارفع الـ AAB عبر Play Console.
