/// جدول إطفاء القرض — منقول حرفياً من `fe_engine/amortize.py`.
///
/// قرارات محفوظة:
///   - الفائدة مركبة لا بسيطة.
///   - خلال الإمهال: الفائدة تُرسمل على الأصل ولا تُدفع.
///   - grace >= term يرفع خطأ صريحاً (بدل جدول صامت بلا سداد).
library;

import 'package:decimal/decimal.dart';
import 'package:rational/rational.dart';

import 'money.dart';

class AmortizationRow {
  final int month;
  final Decimal opening;
  final Decimal interest;
  final Decimal principal;
  final Decimal payment;
  final Decimal closing;
  final bool capitalized;

  const AmortizationRow({
    required this.month,
    required this.opening,
    required this.interest,
    required this.principal,
    required this.payment,
    required this.closing,
    required this.capitalized,
  });
}

List<AmortizationRow> amortizationSchedule({
  required Decimal principal,
  required Decimal annualRate,
  required int termMonths,
  int graceMonths = 0,
  String dayCount = 'ACT/365',
}) {
  if (principal <= Decimal.zero || termMonths <= 0) return [];

  if (graceMonths >= termMonths) {
    throw ArgumentError(
        'فترة الإمهال ($graceMonths) لا يجوز أن تساوي مدة القرض '
        '($termMonths) أو تتجاوزها — لا يوجد سداد للأصل داخل المدة.');
  }

  // معدّل شهري من السنوي حسب day_count — حساب كسري دقيق.
  final annual = annualRate.toRational();
  Rational rMonth;
  if (dayCount == 'ACT/360') {
    rMonth = annual * Rational(BigInt.from(365)) /
        Rational(BigInt.from(360)) /
        Rational(BigInt.from(12));
  } else {
    // ACT/365 و 30E/360
    rMonth = annual / Rational(BigInt.from(12));
  }

  final rows = <AmortizationRow>[];
  Rational opening = principal.toRational();

  // ── مرحلة الإمهال: رسملة الفائدة ─────────────────────────────
  for (var m = 1; m <= graceMonths; m++) {
    final interest = quantized(opening * rMonth, 2);
    final closing = opening + interest.toRational();
    rows.add(AmortizationRow(
      month: m,
      opening: q2r(opening),
      interest: interest,
      principal: Decimal.zero,
      payment: Decimal.zero,
      closing: q2r(closing),
      capitalized: true,
    ));
    opening = closing;
  }

  final remaining = termMonths - rows.length;
  if (remaining <= 0) return rows;

  // ── قسط ثابت على الرصيد الحالي ────────────────────────────────
  Rational paymentR;
  if (rMonth.compareTo(Rational.zero) == 0) {
    paymentR = opening / Rational(BigInt.from(remaining));
  } else {
    final factor = (Rational(BigInt.one) + rMonth).pow(remaining);
    paymentR = opening * rMonth * factor / (factor - Rational(BigInt.one));
  }
  final payment = q2r(paymentR);

  for (var m = rows.length + 1; m <= termMonths; m++) {
    final interest = quantized(opening * rMonth, 2);
    var principalPaid = payment - interest;
    Decimal paymentRow = payment;
    if (m == termMonths) {
      // آخر شهر: تصفية الرصيد بالضبط.
      principalPaid = q2r(opening);
      paymentRow = q2r(opening + interest.toRational());
      rows.add(AmortizationRow(
        month: m,
        opening: q2r(opening),
        interest: interest,
        principal: principalPaid,
        payment: paymentRow,
        closing: Decimal.zero,
        capitalized: false,
      ));
      opening = Rational.zero;
      continue;
    }
    final closing = opening - principalPaid.toRational();
    rows.add(AmortizationRow(
      month: m,
      opening: q2r(opening),
      interest: interest,
      principal: principalPaid,
      payment: paymentRow,
      closing: q2r(closing),
      capitalized: false,
    ));
    opening = closing;
  }

  return rows;
}
