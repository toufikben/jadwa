import 'dart:convert';
import 'dart:io';

import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:jadwa/main.dart';
import 'package:jadwa/src/data/presets.dart';
import 'package:jadwa/src/engine/models.dart';
import 'package:jadwa/src/ui/screens/home_screen.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// يبني القوالب من ملفات الذهبي مباشرة (لا أصول ولا تخزين) —
/// نفس المدخلات التي يستعملها اختبار التطابق، فالنتيجة المتوقعة معلومة.
List<Preset> goldenPresets() {
  Preset one(String file, String title) {
    final raw = File('../../data/golden/$file').readAsStringSync();
    final j = jsonDecode(raw) as Map<String, dynamic>;
    return Preset(
      key: file,
      title: title,
      description: 'مثال افتراضي محسوب مسبقاً',
      inputs: FinancialInputs.fromJson(
          Map<String, dynamic>.from(j['inputs'] as Map)),
      rawInputs: Map<String, dynamic>.from(j['inputs'] as Map),
    );
  }

  return [
    one('case_bakery_blida.dz.json', 'مخبزة — البليدة'),
    one('case_cafe_oran.dz.json', 'مقهى — وهران'),
    one('case_print_algiers.dz.json', 'مطبعة — الجزائر'),
  ];
}

Future<void> pumpApp(WidgetTester tester) async {
  await tester.pumpWidget(JadwaApp(home: HomeScreen(presets: goldenPresets())));
  await tester.pumpAndSettle();
}

Future<void> frames(WidgetTester tester, {int count = 15}) async {
  for (var i = 0; i < count; i++) {
    await tester.pump(const Duration(milliseconds: 120));
  }
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  SharedPreferences.setMockInitialValues({});

  testWidgets('التطبيق يقلع ويعرض القوالب الثلاثة', (tester) async {
    await pumpApp(tester);

    expect(find.text('ابدأ من الصفر'), findsOneWidget);
    expect(find.text('مخبزة — البليدة'), findsOneWidget);
    expect(find.text('مقهى — وهران'), findsOneWidget);
    expect(find.text('مطبعة — الجزائر'), findsOneWidget);
  });

  testWidgets('مثال المخبزة يُحسب ويُظهر NPV الذهبي نفسه', (tester) async {
    await pumpApp(tester);

    await tester.tap(find.text('مخبزة — البليدة'));
    await frames(tester);

    expect(find.text('احسب النتائج'), findsOneWidget);

    await tester.tap(find.text('احسب النتائج'));
    await frames(tester);

    expect(find.text('نتائج — مخبزة — البليدة'), findsOneWidget);
    expect(find.text('صافي القيمة الحالية (NPV)'), findsOneWidget);
    expect(find.text('442,487.51 دج'), findsOneWidget);
    // البصمة تظهر أسفل القائمة — ListView يبني جيرانه بلايين فقط، لذا نمرّر للأسف.
    await tester.drag(
        find.byType(Scrollable).first, const Offset(0, -4000));
    for (var i = 0; i < 10; i++) {
      await tester.pump(const Duration(milliseconds: 100));
    }
    expect(find.textContaining('1f866d80d96a'), findsOneWidget);
  });

  testWidgets('المنهجية تُفتح من الرئيسية', (tester) async {
    await pumpApp(tester);

    await tester.tap(find.byTooltip('المنهجية والحدود'));
    await frames(tester);

    expect(find.text('المنهجية والحدود'), findsWidgets);
    expect(find.textContaining('حتمياً'), findsWidgets);
  });
}
