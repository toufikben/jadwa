/// اختبارات وحدوية لمنطق التحقق من الحقول الرقمية (`numericFieldError`)
/// — كل فرع: مقبول/غير رقمي/سالب/استثناء النمو/أرقام عربية/فواصل.
library;

import 'package:flutter_test/flutter_test.dart';

import 'package:jadwa/src/ui/format.dart';

String? err(String key, String text) =>
    numericFieldError(key: key, label: 'سعر الوحدة', text: text);

void main() {
  group('قيم مقبولة', () {
    test('فارغ = صفر ضمني', () => expect(err('price', ''), isNull));
    test('صفر', () => expect(err('price', '0'), isNull));
    test('عشري بنقطة', () => expect(err('price', '1250.50'), isNull));
    test('فاصل آلاف', () => expect(err('price', '1,500'), isNull));
    test('فاصلة عشرية عربية', () => expect(err('price', '12,5'), isNull));
    test('أرقام عربية مشرقية', () => expect(err('price', '١٢٣'), isNull));
    test('أرقام فارسية', () => expect(err('price', '۱۲۳'), isNull));
    test('نمو سالب مسموح (انكماش)', () => expect(err('growth', '-5'), isNull));
    test('نمو سالب عشري مسموح', () => expect(err('growth', '-0.5'), isNull));
  });

  group('نص غير رقمي — خطأ صريح مسمّى بالحقل', () {
    for (final bad in ['abc', '.', '-', '1.2.3', '12a', 'دج']) {
      test('«$bad» مرفوض', () {
        final e = err('price', bad);
        expect(e, isNotNull);
        expect(e, contains('قيمة غير صالحة'));
        expect(e, contains('سعر الوحدة'));
      });
    }
  });

  group('سالب ممنوع عدا النمو', () {
    test('سعر سالب مرفوض', () {
      final e = err('price', '-5');
      expect(e, isNotNull);
      expect(e, contains('لا يمكن أن يكون سالباً'));
    });
    test('معدّل خصم سالب مرفوض', () {
      final e = numericFieldError(key: 'discount', label: 'معدّل الخصم', text: '-1');
      expect(e, contains('لا يمكن أن يكون سالباً'));
    });
    test('أشهر سالبة مرفوضة', () {
      final e = numericFieldError(key: 'horizon', label: 'الأفق', text: '-12');
      expect(e, contains('لا يمكن أن يكون سالباً'));
    });
  });
}
