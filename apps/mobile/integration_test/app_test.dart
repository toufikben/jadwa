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

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('رحلة كاملة: قالب المخبزة ← حساب ← نتائج ذهبية ← جدول شهري',
      (tester) async {
    SharedPreferences.setMockInitialValues({});
    app.main();
    await tester.pump();

    await waitFor(tester, find.text('ابدأ من الصفر'));

    await tester.tap(find.text('مخبزة — البليدة'));
    await waitFor(tester, find.text('احسب النتائج'));

    await tester.tap(find.text('احسب النتائج'));
    await waitFor(tester, find.text('نتائج — مخبزة — البليدة'));
    // القيمة الذهبية المحسوبة من نفس القالب — تطابق محرّك Python.
    expect(find.text('442,487.51 دج'), findsOneWidget);

    await tester.dragUntilVisible(
      find.text('عرض كل الأشهر'),
      find.byType(Scrollable).first,
      const Offset(0, -320),
    );
    await tester.pump(const Duration(milliseconds: 300));
    await tester.tap(find.text('عرض كل الأشهر'));
    await waitFor(tester, find.text('التدفق الشهري — مخبزة — البليدة'));
  });
}
