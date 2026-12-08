/// أدوات الكمّي (quantization) والتنسيق — منقولة من محرّك بايثون
/// (ROUND_HALF_EVEN مع تطبيع الصفر السالب).
///
/// لا يوجد أي رقم بـ float هنا: كل حساب نقدي عبر `Rational` الدقيق،
/// والتحويل إلى نص عند المخرجات فقط.
library;

import 'package:decimal/decimal.dart';
import 'package:rational/rational.dart';

final Decimal dZero = Decimal.zero;

/// كمّي إلى [scale] خانات كسورية بنظام HALF_EVEN (مصرفية)،
/// مع تطبيع الصفر السالب إلى صفر.
Decimal quantized(Rational r, int scale) {
  final neg = r.signum < 0;
  final a = r.abs();
  final factor = BigInt.from(10).pow(scale);
  final scaled = a * Rational(factor);
  final f = scaled.floor();
  final frac = scaled - Rational(f);
  // frac ∈ [0, 1) لأن floor هو الأرضية الرياضية (سالبة أيضاً).
  final cmp = frac.compareTo(Rational(BigInt.one, BigInt.two));
  BigInt rounded;
  if (cmp < 0) {
    rounded = f;
  } else if (cmp > 0) {
    rounded = f + BigInt.one;
  } else {
    // بالضبط نصف: إلى الزوجي.
    rounded = f.isEven ? f : f + BigInt.one;
  }
  if (rounded == BigInt.zero) return Decimal.zero;
  return Rational(neg ? -rounded : rounded, factor).toDecimal();
}

/// هلّتان (قرشان) — الدقة القياسية لكل القيم النقدية.
Decimal q2(Decimal x) => quantized(x.toRational(), 2);
Decimal q2r(Rational r) => quantized(r, 2);

/// أربع خانات — للنِسب (DSCR).
Decimal q4(Decimal x) => quantized(x.toRational(), 4);
Decimal q4r(Rational r) => quantized(r, 4);

/// تقريب لخانة كسرية N (للتوفيق مع Python round/format).
Decimal qNr(Rational r, int scale) => quantized(r, scale);

bool isZeroD(Decimal x) => x.compareTo(Decimal.zero) == 0;
bool isNegativeD(Decimal x) => x.compareTo(Decimal.zero) < 0;

/// تنسيق بفواصل آلاف — يطابق f-string بـ `,` في بايثون بالضبط:
/// fmtThousands(Decimal.parse('287600.00')) → "287,600.00"
/// fmtThousands(Decimal.parse('26'), fractionDigits: 0) → "26"
String fmtThousands(Decimal v, {int? fractionDigits}) {
  final neg = v.compareTo(Decimal.zero) < 0;
  final a = neg ? -v : v;
  final fd = fractionDigits ?? a.scale;
  final s = a.toStringAsFixed(fd);
  final dot = s.indexOf('.');
  final intPart = dot == -1 ? s : s.substring(0, dot);
  final fracPart = dot == -1 ? null : s.substring(dot);
  final buf = StringBuffer();
  for (var i = 0; i < intPart.length; i++) {
    if (i > 0 && (intPart.length - i) % 3 == 0) buf.write(',');
    buf.write(intPart[i]);
  }
  if (fracPart != null) buf.write(fracPart);
  return (neg ? '-' : '') + buf.toString();
}
