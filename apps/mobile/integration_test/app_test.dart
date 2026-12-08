import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter/widgets.dart';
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
    // لا نفشل الرحلة بسبب لقطة — لكن نطبع السبب في سجل CI.
    debugPrint('shot($name) failed: $e');
  }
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
    );
    expect(find.textContaining('1f866d80d96a'), findsOneWidget);
    await shot(tester, '03-results');

    await tester.dragUntilVisible(
      find.text('عرض كل الأشهر'),
      find.byType(Scrollable).first,
      const Offset(0, -320),
    );
    await tester.pump(const Duration(milliseconds: 300));
    await tester.tap(find.text('عرض كل الأشهر'));
    await waitFor(tester, find.text('التدفق الشهري — مخبزة — البليدة'));
    await shot(tester, '04-monthly');
  });
}
