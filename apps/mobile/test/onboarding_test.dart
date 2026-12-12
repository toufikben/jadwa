import 'package:flutter_test/flutter_test.dart';
import 'package:jadwa/main.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  testWidgets('أول تشغيل: صفحات الشرح تظهر ثم تنتقل للرئيسية عند الإكمال',
      (tester) async {
    SharedPreferences.setMockInitialValues({});
    await tester.pumpWidget(const JadwaApp());
    await tester.pumpAndSettle();

    expect(find.text('قدّر جدوى مشروعك'), findsOneWidget);
    await tester.tap(find.text('التالي'));
    await tester.pumpAndSettle();
    expect(find.text('نتائج مالية حقيقية'), findsOneWidget);

    await tester.tap(find.text('التالي'));
    await tester.pumpAndSettle();
    expect(find.text('ابدأ الآن'), findsOneWidget);

    await tester.tap(find.text('ابدأ الآن'));
    await tester.pumpAndSettle();
    expect(find.text('ابدأ من الصفر'), findsOneWidget);
  });

  testWidgets('تشغيل لاحق (العلم مضبوط): الرئيسية مباشرة بلا شرح',
      (tester) async {
    SharedPreferences.setMockInitialValues({'jadwa.onboarded.v1': true});
    await tester.pumpWidget(const JadwaApp());
    await tester.pumpAndSettle();

    expect(find.text('قدّر جدوى مشروعك'), findsNothing);
    expect(find.text('ابدأ من الصفر'), findsOneWidget);
  });

  testWidgets('التخطي ينهي الشرح فوراً ويدخل الرئيسية', (tester) async {
    SharedPreferences.setMockInitialValues({});
    await tester.pumpWidget(const JadwaApp());
    await tester.pumpAndSettle();

    await tester.tap(find.text('تخطي'));
    await tester.pumpAndSettle();
    expect(find.text('ابدأ من الصفر'), findsOneWidget);
  });
}
