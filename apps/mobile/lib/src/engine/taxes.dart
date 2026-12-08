/// الضرائب الجزائرية — منقولة من `fe_engine/taxes.py`.
/// المنطق والتعليقات القانونية محفوظة كما هي. الحساب بـ Rational دقيق.
library;

import 'package:decimal/decimal.dart';
import 'package:rational/rational.dart';

import 'models.dart';
import 'money.dart';

final Rational _twelve = Rational(BigInt.from(12));

Rational _r(Decimal v) => v.toRational();
Rational _maxR(Rational a, Rational b) => a >= b ? a : b;

int yearOf(int month) => (month - 1) ~/ 12 + 1;

bool isInExemption(TaxRegime regime, int month) =>
    month <= regime.taxExemptionMonths;

/// الضريبة الشهرية + سنة الخروج من IFU المُحدَّثة.
/// `pretaxProfitMonth` ربح قبل الضريبة **بعد** خصم الاهتلاك (مكمّى 2dp).
(Decimal, int?) monthlyTax(
  TaxRegime regime, {
  required int month,
  required Rational revenueMonth,
  required Rational pretaxProfitMonth,
  required Rational annualRevenueTrailing,
  int? ifuExitYear,
}) {
  final year = yearOf(month);

  // ── نافذة الإعفاء (ANADE/ANGEM/CNAC أو علامة ناشئة) ──────────
  if (isInExemption(regime, month)) {
    if (!regime.exemptionKeepsMinimum) {
      return (Decimal.zero, ifuExitYear);
    }
    final floor =
        regime.regime == 'ibs' ? regime.ibsMinimumAnnual : regime.ifuMinimumAnnual;
    return (q2r(_r(floor) / _twelve), ifuExitYear);
  }

  if (regime.regime == 'exempt') {
    return (Decimal.zero, ifuExitYear);
  }

  // ── نظام IFU ─────────────────────────────────────────────────
  if (regime.regime == 'ifu') {
    if (ifuExitYear == null &&
        annualRevenueTrailing > _r(regime.ifuCeiling)) {
      ifuExitYear = year + 2;
    }
    final switched = ifuExitYear != null && year >= ifuExitYear;
    if (!switched) {
      final computed = revenueMonth * _r(regime.ifuRate);
      final floor = _r(regime.ifuMinimumAnnual) / _twelve;
      return (q2r(_maxR(computed, floor)), ifuExitYear);
    }
    // سقط إلى النظام الحقيقي — يُحسب أدناه.
  }

  // ── IBS: على الربح الصافي بعد الاهتلاك ──────────────────────
  final taxable =
      pretaxProfitMonth > Rational.zero ? pretaxProfitMonth : Rational.zero;
  final computed = taxable * _r(regime.ibsRate);
  final floor = _r(regime.ibsMinimumAnnual) / _twelve;
  return (q2r(_maxR(computed, floor)), ifuExitYear);
}

/// يحوّل مبلغاً أدخله المستخدم إلى صافي (HT) إن كان الإدخال شاملاً TVA.
Rational toHt(TaxRegime regime, Decimal amount) {
  if (regime.regime == 'ifu' || !regime.vatRegistered) {
    return _r(amount);
  }
  if (regime.amountsAre == 'HT') {
    return _r(amount);
  }
  return _r(amount) / (Rational(BigInt.one) + _r(regime.vatRate));
}
