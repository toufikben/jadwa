import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:jadwa/main.dart' as app;
import 'package:shared_preferences/shared_preferences.dart';

Future<void> waitFor(
  WidgetTester tester,
  Finder finder, {
  int maxIterations = 100,
}) async {
  for (var i = 0; i < maxIterations; i++) {
    await tester.pump(const Duration(milliseconds: 100));
    if (finder.evaluate().isNotEmpty) return;
  }
  throw StateError('لم يظهر العنصر بعد الانتظار: $finder');
}

/// لقطة شاشة عند الطلب — تعمل مع `flutter drive` على الأجهزة،
/// وتُتجاهل على الويب (يلتقط web لقطاته بأداة المتصفح) وبلا سائق.
/// على Android يلزم تحويل السطح إلى صورة أولاً (convertFlutterSurfaceToImage)
/// وإلا رمى takeScreenshot استثناءً — لذا نحوّل مرة واحدة ثم نلتقط.
bool _surfaceConverted = false;

Future<void> shot(WidgetTester tester, String name) async {
  if (kIsWeb) return;
  final binding = IntegrationTestWidgetsFlutterBinding.instance;
  try {
    if (!_surfaceConverted) {
      await binding.convertFlutterSurfaceToImage();
      _surfaceConverted = true;
    }
    await tester.pumpAndSettle();
    await binding.takeScreenshot(name);
  } catch (e) {
    // السطح قد يكون تَراجع في نهاية اختبار سابق (tearDown المدمج) —
    // أعد التحويل والالتقاط مرة واحدة قبل الاستسلام.
    try {
      await binding.convertFlutterSurfaceToImage();
      await tester.pumpAndSettle();
      await binding.takeScreenshot(name);
    } catch (e2) {
      // لا نفشل الرحلة بسبب لقطة — لكن نطبع السبب في سجل CI.
      debugPrint('shot($name) failed: $e2 (first: $e)');
    }
  }
}

Future<void> backOnce(WidgetTester tester) async {
  // رجوع برمجي لا نقرة: نقرة BackButton تترك Future مُحروسة معلّقة على
  // الويب (DDC) تسمّم الاختبارات اللاحقة بـ Guarded function conflict.
  final nav = tester.state<NavigatorState>(find.byType(Navigator).first);
  nav.pop();
  await tester.pump(const Duration(milliseconds: 350));
  await tester.pump(const Duration(milliseconds: 350));
}

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('رحلة كاملة: قالب المخبزة ← حساب ← نتائج ذهبية ← جدول شهري',
      (tester) async {
    SharedPreferences.setMockInitialValues({});
    app.main();
    await tester.pump();

    await waitFor(tester, find.text('ابدأ من الصفر'));
    await shot(tester, '01-home');

    await tester.tap(find.text('مخبزة — البليدة'));
    await waitFor(tester, find.text('احسب النتائج'));
    await shot(tester, '02-inputs');

    await tester.tap(find.text('احسب النتائج'));
    await waitFor(tester, find.text('نتائج — مخبزة — البليدة'));
    // القيمة الذهبية المحسوبة من نفس القالب — تطابق محرّك Python.
    // (تظهر مرتين على الشاشات العريضة: في البطاقة وفي قائمة NPV بمعدّلات الخصم)
    expect(find.text('442,487.51 دج'), findsWidgets);
    // البصمة المعروضة أسفل القائمة = inputs_hash للذهبي (1f866...) في case_bakery_blida.dz.json
    await tester.dragUntilVisible(
      find.textContaining('1f866d80d96a'),
      find.byType(Scrollable).first,
      const Offset(0, -400),
      maxIteration: 200,
    );
    expect(find.textContaining('1f866d80d96a'), findsOneWidget);
    await shot(tester, '03-results');

    // السيناريوهات فوق زر الأشهر — نرجع إليها بسحب معاكس، ونبدأ بعنوانها
    // (القائمة لا تبني إلا المرئي، فلا يكفي الوصول لعنوان الحساسية وحده).
    await tester.dragUntilVisible(
      find.textContaining('السيناريوهات'),
      find.byType(Scrollable).first,
      const Offset(0, 400),
    );
    expect(find.textContaining('السيناريوهات'), findsWidgets);
    expect(find.textContaining('المتشائم'), findsOneWidget);
    expect(find.textContaining('المتفائل'), findsOneWidget);
    await tester.dragUntilVisible(
      find.textContaining('تحليل الحساسية'),
      find.byType(Scrollable).first,
      const Offset(0, -300),
    );
    await shot(tester, '05-sensitivity');

    // نسخ الملخص — يظهر SnackBar تأكيداً (أو فشلاً صريحاً على منصات بلا حافظة).
    await tester.dragUntilVisible(
      find.text('نسخ ملخص النتائج (نص)'),
      find.byType(Scrollable).first,
      const Offset(0, -400),
    );
    await tester.tap(find.text('نسخ ملخص النتائج (نص)'));
    var snackOk = false;
    for (var i = 0; i < 40 && !snackOk; i++) {
      await tester.pump(const Duration(milliseconds: 100));
      snackOk = find.textContaining('نُسخ الملخص').evaluate().isNotEmpty ||
          find.textContaining('فشل النسخ').evaluate().isNotEmpty;
    }
    expect(snackOk, isTrue);
    // تصريف: دع Clipboard وSnackBar يستقران قبل أي خطوة تالية (ويب خصوصاً).
    await tester.pump(const Duration(seconds: 5));
    await tester.pump(const Duration(milliseconds: 500));

    await tester.dragUntilVisible(
      find.text('عرض كل الأشهر'),
      find.byType(Scrollable).first,
      const Offset(0, 400),
    );
    await tester.pump(const Duration(milliseconds: 300));
    await tester.tap(find.text('عرض كل الأشهر'));
    await waitFor(tester, find.text('التدفق الشهري — مخبزة — البليدة'));
    expect(find.byKey(const Key('cashChart')), findsOneWidget);
    await shot(tester, '04-monthly');

    // الاستمرارية: الحفظ عند الحساب ← زر «متابعة آخر مشروع» في الرئيسية.
    await backOnce(tester); // شهري ← نتائج
    await backOnce(tester); // نتائج ← إدخال
    await backOnce(tester); // إدخال ← رئيسية
    await waitFor(tester, find.textContaining('متابعة آخر مشروع'));
    await tester.tap(find.textContaining('متابعة آخر مشروع'));
    await waitFor(tester, find.text('احسب النتائج'));
    await tester.tap(find.text('احسب النتائج'));
    await waitFor(tester, find.text('نتائج — مخبزة — البليدة'));
    await tester.dragUntilVisible(
      find.textContaining('1f866d80d96a'),
      find.byType(Scrollable).first,
      const Offset(0, -400),
      maxIteration: 200,
    );
    expect(find.textContaining('1f866d80d96a'), findsOneWidget);
    await tester.pumpAndSettle();
  });

  testWidgets('مشروع فارغ: تحذير رأس مال صفري بدل نتيجة صامتة', (tester) async {
    SharedPreferences.setMockInitialValues({});
    app.main();
    await tester.pump();
    await waitFor(tester, find.text('ابدأ من الصفر'));
    await tester.tap(find.text('ابدأ من الصفر'));
    await waitFor(tester, find.text('احسب النتائج'));
    await tester.tap(find.text('احسب النتائج'));
    await waitFor(tester, find.text('نتائج — مشروعي'));
    await tester.dragUntilVisible(
      find.textContaining('رأس المال الابتدائي صفر'),
      find.byType(Scrollable).first,
      const Offset(0, -400),
      maxIteration: 200,
    );
    expect(find.textContaining('رأس المال الابتدائي صفر'), findsOneWidget);
    await shot(tester, '06-blank');
  });

  testWidgets('قالبا مقهى ومطبعة: رحلة حساب كاملة لكل منهما', (tester) async {
    SharedPreferences.setMockInitialValues({});
    app.main();
    await tester.pump();
    await waitFor(tester, find.text('ابدأ من الصفر'));

    await tester.tap(find.text('مقهى — وهران'));
    await waitFor(tester, find.text('احسب النتائج'));
    await tester.tap(find.text('احسب النتائج'));
    await waitFor(tester, find.text('نتائج — مقهى — وهران'));
    expect(find.textContaining('صافي القيمة الحالية (NPV)'), findsWidgets);
    await shot(tester, '07-cafe-results');

    await backOnce(tester);
    await backOnce(tester);
    await waitFor(tester, find.text('ابدأ من الصفر'));

    await tester.tap(find.text('مطبعة — الجزائر'));
    await waitFor(tester, find.text('احسب النتائج'));
    await tester.tap(find.text('احسب النتائج'));
    await waitFor(tester, find.text('نتائج — مطبعة — الجزائر'));
    expect(find.textContaining('صافي القيمة الحالية (NPV)'), findsWidgets);
    await shot(tester, '08-print-results');
  });

  testWidgets('شاشة المنهجية تُفتح من الرئيسية وتُغلق بالرجوع', (tester) async {
    SharedPreferences.setMockInitialValues({});
    app.main();
    await tester.pump();
    await waitFor(tester, find.text('ابدأ من الصفر'));
    await tester.tap(find.byIcon(Icons.menu_book_outlined));
    await waitFor(tester, find.text('المنهجية والحدود'));
    await tester.dragUntilVisible(
      find.text('الدقة والحتمية'),
      find.byType(Scrollable).first,
      const Offset(0, -400),
    );
    expect(find.text('الدقة والحتمية'), findsOneWidget);
    await shot(tester, '09-methodology');
    await backOnce(tester);
    await waitFor(tester, find.text('ابدأ من الصفر'));
  });

  testWidgets('تحقق الإدخال: نص غير رقمي خطأٌ صريح لا صفر صامت', (tester) async {
    SharedPreferences.setMockInitialValues({});
    app.main();
    await tester.pump();
    await waitFor(tester, find.text('ابدأ من الصفر'));
    await tester.tap(find.text('ابدأ من الصفر'));
    await waitFor(tester, find.text('احسب النتائج'));

    await tester.dragUntilVisible(
      find.text('الإيراد والوحدات'),
      find.byType(Scrollable).first,
      const Offset(0, -300),
    );
    await tester.tap(find.text('الإيراد والوحدات'));
    await tester.pump(const Duration(milliseconds: 500));
    await tester.pump(const Duration(milliseconds: 500));

    final priceField = find.widgetWithText(TextField, 'سعر الوحدة');
    await tester.ensureVisible(priceField);
    await tester.pump(const Duration(milliseconds: 300));

    String fieldTextNow() => tester
        .widget<EditableText>(
            find.descendant(of: priceField, matching: find.byType(EditableText)))
        .controller
        .text;

    // محاولة أولى عبر testTextInput (تجاوز IME الحقيقي إن دعمه المنفّذ).
    await tester.tap(priceField);
    await tester.pump(const Duration(milliseconds: 300));
    tester.binding.testTextInput.enterText('abc');
    await tester.pump(const Duration(milliseconds: 300));
    debugPrint('J5 field after testTextInput(abc): «${fieldTextNow()}»');

    await tester.tap(find.text('احسب النتائج'));
    await tester.pump(const Duration(milliseconds: 800));
    if (find.textContaining('قيمة غير صالحة').evaluate().isNotEmpty) {
      // المنطق مُتحقق عبر SnackBar حقيقي.
    } else if (find.text('نتائج — مشروعي').evaluate().isNotEmpty) {
      // محاكي: لوحة الأرقام ترفض الحروف فحُسب الفراغ صفراً. جرّب بالتسلسل
      // إدخالات غير رقمية قد تقبلها لوحات رقمية مختلفة (نقطة يتيمة، نقطتان،
      // سالب) — المنطق نفسه مثبت وحدوياً في validation_test.
      var verified = false;
      for (final candidate in ['.', '1.2.3', '-5']) {
        await backOnce(tester);
        await tester.enterText(priceField, candidate);
        await tester.pump(const Duration(milliseconds: 300));
        debugPrint('J5 candidate «$candidate» -> field «${fieldTextNow()}»');
        await tester.tap(find.text('احسب النتائج'));
        await tester.pump(const Duration(milliseconds: 800));
        if (find.textContaining('قيمة غير صالحة').evaluate().isNotEmpty ||
            find.textContaining('لا يمكن أن يكون سالباً').evaluate().isNotEmpty) {
          verified = true;
          break;
        }
        if (find.text('نتائج — مشروعي').evaluate().isEmpty) break;
      }
      expect(verified, isTrue,
          reason: 'لم تظهر رسالة تحقق بعد أي إدخال غير رقمي أو سالب');
    } else {
      fail('لا رسالة خطأ ولا نتائج بعد إدخال غير رقمي في حقل السعر');
    }
    expect(find.text('احسب النتائج'), findsOneWidget);

    // دع SnackBar يختفي كي لا يغطي زر الحساب، ثم صحّح واحسب بنجاح.
    await tester.pump(const Duration(seconds: 5));
    await tester.pump(const Duration(milliseconds: 300));
    await tester.enterText(priceField, '100');
    await tester.tap(find.text('احسب النتائج'));
    await waitFor(tester, find.text('نتائج — مشروعي'));
  });

  testWidgets('قاعدة HT+IBS بلا تسجيل TVA: خطأ قانوني صريح', (tester) async {
    SharedPreferences.setMockInitialValues({});
    app.main();
    await tester.pump();
    await waitFor(tester, find.text('ابدأ من الصفر'));
    await tester.tap(find.text('ابدأ من الصفر'));
    await waitFor(tester, find.text('احسب النتائج'));

    await tester.dragUntilVisible(
      find.text('الضرائب والاشتراكات'),
      find.byType(Scrollable).first,
      const Offset(0, -300),
    );
    await tester.tap(find.text('الضرائب والاشتراكات'));
    await tester.pump(const Duration(milliseconds: 500));
    await tester.pump(const Duration(milliseconds: 500));

    await tester.ensureVisible(find.text('IBS'));
    await tester.tap(find.text('IBS'));
    await tester.pump(const Duration(milliseconds: 300));

    final ttcMenu = find.text('هل الأسعار المُدخلة تشمل TVA؟');
    await tester.ensureVisible(ttcMenu);
    await tester.pump(const Duration(milliseconds: 300));
    await tester.tap(ttcMenu);
    await tester.pump(const Duration(milliseconds: 500));
    await tester.tap(find.text('لا — HT').last);
    await tester.pump(const Duration(milliseconds: 300));

    await tester.tap(find.text('احسب النتائج'));
    await waitFor(tester, find.textContaining('بلا تسجيل TVA'));
    expect(find.text('احسب النتائج'), findsOneWidget);
    // تصريف SnackBar قبل نهاية الاختبار (يمنع تسرب مؤقّتات على الويب).
    await tester.pump(const Duration(seconds: 5));
  });
}
