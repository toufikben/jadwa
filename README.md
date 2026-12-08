# جدوى — Jadwa

تقدير جدوى المشاريع الصغيرة في الجزائر: محرّك مالي **حتمي 100%** + تطبيق Flutter عربي RTL يعمل **بلا إنترنت وبلا حساب**.

> أداة تقدير، ليست نصيحة مالية أو ضريبية. لا تجلب أسعار سوق ولا تفترض طلباً؛ تحسب أرقامك أنت.

## المحتوى

| المسار | الوصف |
| --- | --- |
| `services/engine/` | المحرّك المرجعي بـ Python (مصدر الحقيقة للحساب) |
| `data/golden/` | ثلاث حالات ذهبية تقفل الأرقام (مخبزة/مقهى/مطبعة) |
| `apps/mobile/` | تطبيق Flutter (Android) — نقل المحرّك إلى Dart |
| `apps/mobile/test/golden_parity_test.dart` | تطابق Dart مع Python حالةً بحالة |
| `.github/workflows/jadwa-apk.yml` | بناء APK + اختبار على محاكي Android |

## المعمارية

- **الحتمية**: كل حساب نقدي بـ `Rational` الدقيق داخل المحرّك، والتقريب مصرفي
  (`ROUND_HALF_EVEN`) إلى هللتين عند العرض فقط. لا `float` في أي مبلغ.
- **بصمة المدخلات**: `SHA-256` لـ JSON قانوني (مفاتيح مرتّبة) — أي تغيير يغيّر البصمة.
- **الشاشات**: الرئيسية، المدخلات، النتائج، التدفق الشهري، المنهجية (5 شاشات، RTL).
- **الخصوصية**: لا شبكة، لا تحليلات، لا حساب. آخر مدخلات تُحفظ محلياً على الجهاز فقط.

## التطوير والتحقق محلياً

```bash
cd apps/mobile
flutter pub get
flutter analyze          # صفر ملاحظات
flutter test             # تطابق ذهبي + اختبارات دخان
```

اختبار المحاكي (يحتاج جهازاً متصلاً أو محاكياً يعمل):

```bash
cd apps/mobile
flutter test integration_test/app_test.dart
```

## النشر

`.github/workflows/jadwa-apk.yml`:

- `build-apk`: تحليل + اختبارات + `flutter build apk --release` + رفع الـ APK كـ artifact.
- `emulator-test`: تشغيل رحلة كاملة على محاكي Android API 34.

قالب Flutter يوقّع `release` بمفتاح debug افتراضياً؛ للنشر على المتجر أضف
keystore عبر أسرار GitHub ثم `signingConfigs` في `android/app/build.gradle.kts`.

## الحالات الذهبية

الدلاء: مخبزة (البليدة)، مقهى (وهران)، مطبعة (الجزائر).
القيم المتوقعة محفوظة في `data/golden/*.dz.json`، وأي انحراف يفشل الاختبار.
