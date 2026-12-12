import 'package:flutter_test/flutter_test.dart';
import 'package:jadwa/main.dart';
import 'package:jadwa/src/ui/screens/home_screen.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// يضخّ إطارات حتى يظهر العنصر (بوابة التفضيلات غير متزامنة — لا نعتمد
/// على pumpAndSettle وحده مع الشاشات غير المتزامنة).
Future<void> pumpUntil(WidgetTester tester, Finder finder) async {
  for (var i = 0; i < 100; i++) {
    await tester.pump(const Duration(milliseconds: 100));
    if (finder.evaluate().isNotEmpty) return;
  }
  fail('لم يظهر العنصر المطلوب: $finder');
}

void main() {
  testWidgets('أول تشغيل: صفحات الشرح تظهر ثم تنتقل للرئيسية عند الإكمال',
      (tester) async {
    SharedPreferences.setMockInitialValues({});
    await tester.pumpWidget(const JadwaApp());

    await pumpUntil(tester, find.text('قدّر جدوى مشروعك'));
    await tester.tap(find.text('التالي'));
    await pumpUntil(tester, find.text('نتائج مالية حقيقية'));

    await tester.tap(find.text('التالي'));
    await pumpUntil(tester, find.text('ابدأ الآن'));

    await tester.tap(find.text('ابدأ الآن'));
    // الرئيسية كنوع ودجت (نصها يعتمد تحميل قوالب غير متزامن في الاختبارات).
    await pumpUntil(tester, find.byType(HomeScreen));
  });

  testWidgets('تشغيل لاحق (العلم مضبوط): الرئيسية مباشرة بلا شرح',
      (tester) async {
    SharedPreferences.setMockInitialValues({'jadwa.onboarded.v1': true});
    await tester.pumpWidget(const JadwaApp());

    await pumpUntil(tester, find.byType(HomeScreen));
    expect(find.text('قدّر جدوى مشروعك'), findsNothing);
  });

  testWidgets('التخطي ينهي الشرح فوراً ويدخل الرئيسية', (tester) async {
    SharedPreferences.setMockInitialValues({});
    await tester.pumpWidget(const JadwaApp());

    await pumpUntil(tester, find.text('تخطي'));
    await tester.tap(find.text('تخطي'));
    await pumpUntil(tester, find.byType(HomeScreen));
  });
}
