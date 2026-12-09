/// اختبارات وحدوية لعلم استحقاق Pro وتصدير PDF المجاني الواحد.
library;

import 'package:flutter_test/flutter_test.dart';
import 'package:jadwa/src/data/entitlement.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  setUp(() => SharedPreferences.setMockInitialValues({}));

  test('الافتراضي مجاني والتصدير المجاني متاح', () async {
    expect(await Entitlement.isPro(), isFalse);
    expect(await Entitlement.freePdfAvailable(), isTrue);
  });

  test('setPro يقلب العلم', () async {
    await Entitlement.setPro(true);
    expect(await Entitlement.isPro(), isTrue);
    await Entitlement.setPro(false);
    expect(await Entitlement.isPro(), isFalse);
  });

  test('استهلاك التصدير المجاني مرة واحدة', () async {
    await Entitlement.consumeFreePdf();
    expect(await Entitlement.freePdfAvailable(), isFalse);
    await Entitlement.consumeFreePdf();
    expect(await Entitlement.freePdfAvailable(), isFalse);
  });
}
