import 'package:decimal/decimal.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:jadwa/src/engine/money.dart';
import 'package:jadwa/src/ui/format.dart';

void main() {
  group('tryParseNumber', () {
    test('فواصل الآلاف تُهمَل', () {
      expect(tryParseNumber('1,500'), Decimal.fromInt(1500));
      expect(tryParseNumber('1,500,000'), Decimal.fromInt(1500000));
      expect(tryParseNumber('1 500 000'), Decimal.fromInt(1500000));
    });

    test('الفاصلة العشرية تُقبل', () {
      expect(tryParseNumber('12,5'), Decimal.parse('12.5'));
      expect(tryParseNumber('12.50'), Decimal.parse('12.5'));
      expect(tryParseNumber('12٫5'), Decimal.parse('12.5'));
    });

    test('الأرقام العربية والفارسية', () {
      expect(tryParseNumber('١٢٣٤'), Decimal.fromInt(1234));
      expect(tryParseNumber('۱۲۳۴'), Decimal.fromInt(1234));
      expect(tryParseNumber('١٢,٥'), Decimal.parse('12.5'));
    });

    test('القيم الفارغة أو غير الصالحة', () {
      expect(tryParseNumber(''), isNull);
      expect(tryParseNumber('   '), isNull);
      expect(tryParseNumber('-'), isNull);
      expect(tryParseNumber('.'), isNull);
      expect(tryParseNumber('abc'), isNull);
    });

    test('السالب', () {
      expect(tryParseNumber('-250'), Decimal.fromInt(-250));
      expect(tryParseNumber('-1,50'), Decimal.parse('-1.5'));
    });
  });

  test('fmtThousands يطابق تنسيق بايثون', () {
    expect(fmtThousands(Decimal.parse('287600'), fractionDigits: 2), '287,600.00');
    expect(fmtThousands(Decimal.parse('-0.0121'), fractionDigits: 4), '-0.0121');
    expect(fmtThousands(Decimal.parse('26'), fractionDigits: 0), '26');
  });
}
