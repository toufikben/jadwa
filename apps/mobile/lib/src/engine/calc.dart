/// المحرّك الأساسي — منقول من `fe_engine/calc.py`.
/// حتمي 100%: نفس المدخلات ⇒ نفس المخرجات بايت ببايت.
library;

import 'dart:math' as math;

import 'package:decimal/decimal.dart';
import 'package:rational/rational.dart';

import 'amortize.dart';
import 'canonical.dart';
import 'models.dart';
import 'money.dart';
import 'taxes.dart';

const String engineVersion = '2.0.0';

/// ثلاثة معدّلات خصم بمصادر — منقولة من Python حرفياً.
const List<(String key, String rate, String source)> kDiscountScenarios = [
  ('policy', '0.0250', 'معدّل التوجيه — بنك الجزائر، تعليمة 02-2026'),
  ('reference', '0.0574', 'الفائدة المرجعية متوسط/طويل الأجل — 2026-S2'),
  ('leasing', '0.1009', 'الإيجار التمويلي — 2026-S2'),
];

// ══ المخرجات ═══════════════════════════════════════════════════════════

class MonthlyRow {
  final int month;
  final Decimal units;
  final Decimal price;
  final Decimal revenue;
  final Decimal cogs;
  final Decimal opex;
  final Decimal ebitda;
  final Decimal depreciation;
  final Decimal taxableBase;
  final Decimal tax;
  final Decimal vatDue;
  final Decimal debtService;
  final Decimal ownerDraw;
  final Decimal netCashFlow;
  final Decimal cumulativeCash;
  final bool isCashNegative;
  final Decimal socialEmployer;
  final Decimal casnos;

  const MonthlyRow({
    required this.month,
    required this.units,
    required this.price,
    required this.revenue,
    required this.cogs,
    required this.opex,
    required this.ebitda,
    required this.depreciation,
    required this.taxableBase,
    required this.tax,
    required this.vatDue,
    required this.debtService,
    required this.ownerDraw,
    required this.netCashFlow,
    required this.cumulativeCash,
    required this.isCashNegative,
    required this.socialEmployer,
    required this.casnos,
  });
}

class EngineWarning {
  final String code;
  final String severity; // info | caution | critical
  final String messageAr;
  final String? field;

  const EngineWarning({
    required this.code,
    required this.severity,
    required this.messageAr,
    this.field,
  });
}

class DiscountRateRow {
  final String key;
  final Decimal rate;
  final Decimal npv;
  final String sourceAr;

  const DiscountRateRow({
    required this.key,
    required this.rate,
    required this.npv,
    required this.sourceAr,
  });
}

class StressTest {
  final Decimal bepUnits;
  final Decimal avgUnits;
  final Decimal? tolerancePct;
  final String verdict;

  const StressTest({
    required this.bepUnits,
    required this.avgUnits,
    required this.tolerancePct,
    required this.verdict,
  });
}

class FinancialOutputs {
  final String engineVersion;
  final String inputsHash;
  final String country;
  final String currency;
  final int horizonMonths;
  final Decimal discountRateAnnual;

  final Decimal npv;
  final List<DiscountRateRow> npvByRate;
  final Decimal? irr;
  final String? irrNote;
  final int? paybackMonth;
  final Decimal bepUnitsMonth;
  final Decimal bepValueMonth;
  final Decimal safetyMarginPct;
  final StressTest? stress;
  final Decimal? dscrMin;
  final Decimal grossMarginPct;
  final Decimal runwayMonths;
  final int? firstCashNegativeMonth;
  final Decimal peakFundingGap;
  final Decimal initialCapex;
  final Decimal workingCapitalNeed;

  /// سنة الخروج من IFU إن حدث تجاوز السقف — null يعني بقي في IFU طوال الأفق.
  final int? ifuExitYear;

  final List<MonthlyRow> monthly;
  final List<EngineWarning> warnings;

  const FinancialOutputs({
    required this.engineVersion,
    required this.inputsHash,
    required this.country,
    required this.currency,
    required this.horizonMonths,
    required this.discountRateAnnual,
    required this.npv,
    required this.npvByRate,
    required this.irr,
    required this.irrNote,
    required this.paybackMonth,
    required this.bepUnitsMonth,
    required this.bepValueMonth,
    required this.safetyMarginPct,
    required this.stress,
    required this.dscrMin,
    required this.grossMarginPct,
    required this.runwayMonths,
    required this.firstCashNegativeMonth,
    required this.peakFundingGap,
    required this.initialCapex,
    required this.workingCapitalNeed,
    required this.ifuExitYear,
    required this.monthly,
    required this.warnings,
  });
}

// ══ داخليات ═══════════════════════════════════════════════════════════

Rational _max2(Rational a, Rational b) => a >= b ? a : b;

Rational _sumRationals(Iterable<Rational> xs) =>
    xs.fold(Rational.zero, (a, b) => a + b);

/// (1+r)^(-m/12) — كسري لا سنوي.
Decimal _discountFactor(Decimal annualRate, int month) {
  if (annualRate.compareTo(Decimal.zero) == 0) return Decimal.one;
  final base = 1.0 + annualRate.toDouble();
  final exp = -month / 12.0;
  return Decimal.parse(math.pow(base, exp).toString());
}

Rational _growthUnits(FinancialInputs inp, int month) {
  final rev = inp.revenue;
  final eff = math.min(month, rev.maturityMonth);
  final g = Rational(BigInt.one) + rev.growthPctMonth.toRational();
  final grown = rev.unitsMonth1.toRational() * g.pow(eff - 1);

  final season = rev.seasonality[(month - 1) % 12].toRational();

  Rational ramp = Rational(BigInt.one);
  if (inp.rampUpMonths > 0 && month <= inp.rampUpMonths) {
    ramp = Rational(BigInt.from(month)) / Rational(BigInt.from(inp.rampUpMonths));
  }
  return grown * season * ramp;
}

Rational _trailingAnnual(List<Rational> history, int uptoMonth) {
  final start = math.max(0, uptoMonth - 12);
  return _sumRationals(history.sublist(start));
}

List<EngineWarning> _capacityWarnings(
    FinancialInputs inp, int? ifuExitYear) {
  final warnings = <EngineWarning>[];
  final priceHt = toHt(inp.tax, inp.revenue.pricePerUnit);
  final unitVarR = inp.opexVariable.unitCost.toRational() +
      inp.opexVariable.packagingUnit.toRational() +
      inp.opexVariable.deliveryUnit.toRational() +
      priceHt * inp.opexVariable.commissionPct.toRational();

  if (priceHt <= unitVarR) {
    warnings.add(const EngineWarning(
      code: 'PRICE_AT_OR_BELOW_VARIABLE_COST',
      severity: 'critical',
      messageAr:
          'سعر البيع أقل من أو يساوي التكلفة المتغيّرة للوحدة. كل وحدة تُبيعها تزيد الخسارة.',
      field: 'revenue.price_per_unit',
    ));
  }
  if (inp.capex.subtotal <= Decimal.zero) {
    warnings.add(const EngineWarning(
      code: 'ZERO_CAPEX',
      severity: 'critical',
      messageAr: 'رأس المال الابتدائي صفر — النموذج لا يعكس مشروعاً حقيقياً.',
      field: 'capex',
    ));
  }

  final gap = inp.fundingGapAtStart;
  if (gap > Decimal.zero) {
    warnings.add(EngineWarning(
      code: 'FUNDING_GAP',
      severity: 'caution',
      messageAr:
          'التمويل المتاح أقل من الحاجة الابتدائية بـ ${fmtThousands(gap, fractionDigits: 2)} دج. هذه فجوة تمويل ابتدائية — الحل تمويل إضافي، لا تحسين تشغيلي.',
      field: 'financing.own_equity',
    ));
  }

  if (inp.tax.regime == 'ibs' && !inp.tax.vatRegistered) {
    warnings.add(const EngineWarning(
      code: 'REAL_REGIME_WITHOUT_VAT',
      severity: 'critical',
      messageAr:
          'النظام الحقيقي يُلزم بالتسجيل في TVA قانوناً. الحساب الحالي بلا TVA — النتيجة متفائلة.',
      field: 'tax.vat_registered',
    ));
  }

  if (inp.tax.regime == 'ifu' &&
      inp.tax.taxExemptionMonths == 0 &&
      inp.tax.ifuRate.compareTo(Decimal.zero) == 0) {
    warnings.add(const EngineWarning(
      code: 'IFU_RATE_ZERO',
      severity: 'critical',
      messageAr:
          'معدّل IFU صفر بلا إعفاء معلن — ضريبة مستحقة لم تُحتسب على الأرجح.',
      field: 'tax.ifu_rate',
    ));
  }

  if (inp.opexFixed.salariesMonth > Decimal.zero) {
    final social =
        q2r(inp.opexFixed.employerSocialMonth(inp.tax.cnasEmployerPct));
    warnings.add(EngineWarning(
      code: 'CNAS_EMPLOYER_CONTRIBUTION',
      severity: 'info',
      messageAr:
          'اشتراك CNAS على المشغّل: ${fmtThousands(social, fractionDigits: 2)} دج/شهر (${fmtThousands(q2(inp.tax.cnasEmployerPct * Decimal.fromInt(100)), fractionDigits: 0)}% من ${fmtThousands(q2(inp.opexFixed.salariesMonth), fractionDigits: 2)}) — مُضمَّن في الحساب.',
      field: 'opex_fixed.salaries_month',
    ));
  }

  if (inp.tax.casnosInOpex) {
    final monthly12 = q2r(inp.tax.casnosAnnual.toRational() /
        Rational(BigInt.from(12)));
    warnings.add(EngineWarning(
      code: 'CASNOS_CONTRIBUTION',
      severity: 'info',
      messageAr:
          'اشتراك CASNOS: ${fmtThousands(q2(inp.tax.casnosAnnual), fractionDigits: 2)} دج/سنة (${fmtThousands(monthly12, fractionDigits: 2)} دج/شهر) — يُدفع حتى لو كان المشروع خاسراً.',
      field: 'tax.casnos_annual',
    ));
  }

  if (inp.tax.taxExemptionMonths > 0) {
    warnings.add(EngineWarning(
      code: 'TAX_EXEMPTION_APPLIED',
      severity: 'info',
      messageAr:
          'إعفاء ضريبي: ${inp.tax.taxExemptionMonths} شهراً من تاريخ التشغيل. الحد الأدنى يبقى مستحقاً أثناء الإعفاء.',
      field: 'tax.tax_exemption_months',
    ));
  }

  if (ifuExitYear != null) {
    warnings.add(EngineWarning(
      code: 'IFU_CEILING_EXCEEDED',
      severity: 'caution',
      messageAr:
          'تجاوزت سقف IFU. تبقى في IFU حتى نهاية السنة ${ifuExitYear - 1}، ثم تنتقل إلى النظام الحقيقي (IBS على الربح) من السنة $ifuExitYear، ولا رجوع إلى IFU بعدها.',
      field: 'tax.ifu_ceiling',
    ));
  }

  if (inp.ownerDrawMonth > Decimal.zero) {
    warnings.add(EngineWarning(
      code: 'OWNER_DRAW_NOT_EXPENSE',
      severity: 'info',
      messageAr:
          'سحب المالك: ${fmtThousands(q2(inp.ownerDrawMonth), fractionDigits: 2)} دج/شهر — نقد يخرج من المشروع. ليس مصروفاً ضريبياً، لكنه يؤثر في السيولة.',
      field: 'owner_draw_month',
    ));
  }

  if (inp.capex.annualDepreciationRational > Rational.zero) {
    warnings.add(EngineWarning(
      code: 'DEPRECIATION_IS_NON_CASH',
      severity: 'info',
      messageAr:
          'الاستهلاك (الاهتلاك): ${fmtThousands(q2r(inp.capex.annualDepreciationRational), fractionDigits: 2)} دج/سنة يُخصم من الوعاء الضريبي (قيد محاسبي، لا نقد يخرج).',
      field: 'capex',
    ));
  }

  return warnings;
}

// ══ المحرّك ═══════════════════════════════════════════════════════════

StressTest _stressTest(Rational bepUnits, Rational avgUnits) {
  if (avgUnits <= Rational.zero || bepUnits <= Rational.zero) {
    return StressTest(
      bepUnits: q2r(bepUnits),
      avgUnits: q2r(avgUnits),
      tolerancePct: null,
      verdict: 'insufficient_data',
    );
  }
  final tolerance = (avgUnits - bepUnits) / avgUnits * Rational(BigInt.from(100));
  final tDec = q2r(tolerance);
  final tDouble = double.parse(tDec.toString());
  String verdict;
  if (tDouble < 0) {
    verdict = 'already_below_bep';
  } else if (tDouble < 10) {
    verdict = 'very_fragile';
  } else if (tDouble < 25) {
    verdict = 'fragile';
  } else if (tDouble < 40) {
    verdict = 'moderate';
  } else {
    verdict = 'robust';
  }
  return StressTest(
    bepUnits: q2r(bepUnits),
    avgUnits: q2r(avgUnits),
    tolerancePct: tDec,
    verdict: verdict,
  );
}

double? _irrMonthly(List<double> flows) {
  double f(double r) {
    var s = 0.0;
    for (var t = 0; t < flows.length; t++) {
      s += flows[t] / math.pow(1.0 + r, t);
    }
    return s;
  }

  const grid = [
    -0.99, -0.9, -0.8, -0.7, -0.6, -0.5, -0.4, -0.35, -0.3, -0.25, -0.2,
    -0.15, -0.1, -0.05, 0.0, 0.05, 0.1, 0.15, 0.2, 0.3, 0.5, 0.75, 1.0, 2.0,
  ];
  double bracketLo = 0.0, bracketHi = 0.0;
  var found = false;
  double prevF = f(grid.first);
  if (prevF == 0) return grid.first;
  for (var i = 1; i < grid.length; i++) {
    final cur = f(grid[i]);
    if (cur == 0) return grid[i];
    if ((prevF < 0) != (cur < 0)) {
      bracketLo = grid[i - 1];
      bracketHi = grid[i];
      found = true;
      break;
    }
    prevF = cur;
  }
  if (!found) return null;
  var lo = bracketLo, hi = bracketHi;
  for (var i = 0; i < 200; i++) {
    final mid = (lo + hi) / 2;
    final fm = f(mid);
    if (fm == 0) return mid;
    if ((f(lo) < 0) != (fm < 0)) {
      hi = mid;
    } else {
      lo = mid;
    }
  }
  return (lo + hi) / 2;
}

FinancialOutputs compute(FinancialInputs inp) {
  final schedule = amortizationSchedule(
    principal: inp.financing.loanPrincipal,
    annualRate: inp.financing.effectiveBankRate,
    termMonths: inp.financing.termMonths,
    graceMonths: inp.financing.graceMonths,
    dayCount: inp.financing.dayCount,
  );
  final softSchedule = amortizationSchedule(
    principal: inp.financing.softLoanPrincipal,
    annualRate: inp.financing.softLoanAnnualRate,
    termMonths: inp.financing.softLoanTermMonths,
    graceMonths: inp.financing.softLoanGraceMonths,
    dayCount: inp.financing.dayCount,
  );
  final sched = {for (final r in schedule) r.month: r};
  final softSched = {for (final r in softSchedule) r.month: r};

  final horizon = inp.horizonMonths;
  final fixedMonthlyR = inp.opexFixed.monthly(inp.tax.cnasEmployerPct);
  final socialMonthR =
      inp.opexFixed.employerSocialMonth(inp.tax.cnasEmployerPct);
  final casnosR = inp.tax.casnosInOpex
      ? inp.tax.casnosAnnual.toRational() / Rational(BigInt.from(12))
      : Rational.zero;
  final commissionPct = inp.opexVariable.commissionPct.toRational();
  final initialNeedR = inp.initialCashNeedRational;
  final monthlyDepR = inp.capex.monthlyDepreciation;
  final depQ = q2r(monthlyDepR);

  final priceGrossR = inp.revenue.pricePerUnit.toRational();
  final priceNetR = toHt(inp.tax, inp.revenue.pricePerUnit);
  final cogsNetUnitR = toHt(inp.tax, inp.opexVariable.unitCogs);
  final cogsGrossUnitR = inp.opexVariable.unitCogs.toRational();

  final rows = <MonthlyRow>[];
  var cash = Rational.zero;
  final revenueHistory = <Rational>[];
  int? ifuExitYear;

  for (var m = 1; m <= horizon; m++) {
    final units = _growthUnits(inp, m);
    final revenueGrossR = units * priceGrossR;
    final revenueNetR = units * priceNetR;
    final cogsNetR = units * cogsNetUnitR;

    final vatApplies = inp.tax.regime != 'ifu' &&
        inp.tax.vatRegistered &&
        inp.tax.vatRate.compareTo(Decimal.zero) > 0;
    Rational vatCollected = Rational.zero;
    Rational vatDeductible = Rational.zero;
    if (inp.tax.amountsAre == 'TTC') {
      vatCollected = revenueGrossR - revenueNetR;
      vatDeductible = units * (cogsGrossUnitR - cogsNetUnitR);
    } else if (vatApplies) {
      vatCollected = revenueNetR * inp.tax.vatRate.toRational();
      vatDeductible = cogsNetR * inp.tax.vatRate.toRational();
    }
    final vatDueR = _max2(Rational.zero, vatCollected - vatDeductible);

    final commissionR = revenueNetR * commissionPct;
    final opexR = fixedMonthlyR + commissionR;
    final ebitdaR = revenueNetR - cogsNetR - opexR - casnosR;

    final ebitdaQ = q2r(ebitdaR);
    final taxableBase = ebitdaQ - depQ; // 2dp - 2dp = exact

    revenueHistory.add(revenueGrossR);
    final trailing = _trailingAnnual(revenueHistory, m);

    final (taxDec, newExit) = monthlyTax(
      inp.tax,
      month: m,
      revenueMonth: revenueGrossR,
      pretaxProfitMonth: taxableBase.toRational(),
      annualRevenueTrailing: trailing,
      ifuExitYear: ifuExitYear,
    );
    ifuExitYear = newExit;

    final debtServiceR = ((sched[m]?.payment ?? Decimal.zero) +
            (softSched[m]?.payment ?? Decimal.zero))
        .toRational();

    final netR = ebitdaR -
        taxDec.toRational() -
        debtServiceR -
        inp.ownerDrawMonth.toRational();
    cash += netR;

    rows.add(MonthlyRow(
      month: m,
      units: q2r(units),
      price: q2r(priceNetR),
      revenue: q2r(revenueNetR),
      cogs: q2r(cogsNetR),
      opex: q2r(opexR),
      ebitda: ebitdaQ,
      depreciation: depQ,
      taxableBase: taxableBase,
      tax: taxDec,
      vatDue: q2r(vatDueR),
      debtService: q2r(debtServiceR),
      ownerDraw: q2(inp.ownerDrawMonth),
      netCashFlow: q2r(netR),
      cumulativeCash: q2r(cash),
      isCashNegative: cash.compareTo(Rational.zero) < 0,
      socialEmployer: q2r(socialMonthR),
      casnos: q2r(casnosR),
    ));
  }

  // ── NPV عند ثلاثة معدّلات ─────────────────────────────────────
  final discountRows = <DiscountRateRow>[];
  var npvAtDefault = Decimal.zero;
  var seenDefault = false;
  for (final (key, rateStr, source) in kDiscountScenarios) {
    final rate = Decimal.parse(rateStr);
    final npv = _npvAt(rate, initialNeedR, rows);
    discountRows.add(DiscountRateRow(key: key, rate: rate, npv: npv, sourceAr: source));
    if (rate.compareTo(inp.discountRateAnnual) == 0) {
      npvAtDefault = npv;
      seenDefault = true;
    }
  }
  if (!seenDefault) {
    npvAtDefault = _npvAt(inp.discountRateAnnual, initialNeedR, rows);
  }

  // ── IRR ──────────────────────────────────────────────────────
  final flows = <double>[
    -(initialNeedR.numerator.toDouble() / initialNeedR.denominator.toDouble()),
    for (final r in rows)
      (r.ebitda - r.tax).toDouble(),
  ];
  final irrMonthly = _irrMonthly(flows);
  Decimal? irr;
  String? irrNote;
  String? irrCode;
  if (irrMonthly == null || irrMonthly <= -1.0) {
    irrCode = 'IRR_NO_CONVERGENCE';
    irrNote = 'لم يتقارب IRR — التدفقات لا تعبر الصفر. راجع رأس المال أو الأسعار.';
  } else {
    final annual = math.pow(1.0 + irrMonthly, 12) - 1.0;
    if (!annual.isFinite) {
      irrCode = 'IRR_OUT_OF_RANGE';
      irrNote = 'IRR خارج النطاق المعقول (تدفقات متطرّفة).';
    } else {
      irr = Decimal.parse(annual.toStringAsFixed(6));
    }
  }

  final irrWarnings = <EngineWarning>[];
  if (irrCode != null && irrNote != null) {
    irrWarnings.add(EngineWarning(
      code: irrCode,
      severity: 'caution',
      messageAr: irrNote,
      field: 'discount_rate_annual',
    ));
  }

  // ── Payback — على أموال المالك ────────────────────────────────
  final loans = inp.financing.loanPrincipal + inp.financing.softLoanPrincipal;
  var equityR = (initialNeedR - loans.toRational());
  if (equityR.compareTo(Rational.zero) < 0) equityR = Rational.zero;
  var cum = Rational.zero;
  int? payback;
  for (final r in rows) {
    cum += (r.netCashFlow + r.ownerDraw).toRational();
    if (payback == null && cum >= equityR) {
      payback = r.month;
    }
  }

  // ── BEP ──────────────────────────────────────────────────────
  final unitVarR = inp.opexVariable.unitCost.toRational() +
      inp.opexVariable.packagingUnit.toRational() +
      inp.opexVariable.deliveryUnit.toRational() +
      priceNetR * commissionPct;
  final contribR = priceNetR - unitVarR;
  final bepFixedR =
      fixedMonthlyR + (inp.tax.casnosInOpex ? casnosR : Rational.zero);
  final bepUnitsR = contribR > Rational.zero
      ? bepFixedR / contribR
      : Rational.zero;
  final bepValueR = bepUnitsR * priceNetR;

  final avgUnitsR = _sumRationals(
          rows.map((r) => r.units.toRational())) /
      Rational(BigInt.from(rows.length));
  final marginR = avgUnitsR > Rational.zero
      ? (avgUnitsR - bepUnitsR) / avgUnitsR * Rational(BigInt.from(100))
      : Rational.zero;

  // ── DSCR (الأدنى) ─────────────────────────────────────────────
  Rational? dscrMin;
  for (final r in rows) {
    if (r.debtService > Decimal.zero) {
      final cfads = (r.ebitda - r.tax).toRational();
      final d = cfads / r.debtService.toRational();
      if (dscrMin == null || d < dscrMin) dscrMin = d;
    }
  }

  // ── هامش الربح الإجمالي ───────────────────────────────────────
  // ملاحظة تطابق: Python يخصم `fixed_monthly` **المتضمّن CASNOS** هنا
  // (المتغيّر نفسه المستخدم في BEP)، لا الذي بُني به `opex` الشهري.
  // تحقّق تجريبي على ذهبي المخبز: 60.83 (بلا CASNOS) مقابل 61.87 (مع CASNOS)
  // والذهبي = 61.87 ⇒ نُكرّر سلوك Python حرفياً.
  final totRev = rows.fold(Decimal.zero, (s, r) => s + r.revenue);
  final totCogs = rows.fold(Decimal.zero, (s, r) => s + r.cogs);
  final fixedInclCasnosR = fixedMonthlyR + casnosR;
  var totCommR = Rational.zero;
  for (final r in rows) {
    totCommR += r.opex.toRational() - fixedInclCasnosR;
  }
  final grossMarginR = totRev > Decimal.zero
      ? (totRev.toRational() - totCogs.toRational() - totCommR) /
          totRev.toRational() *
          Rational(BigInt.from(100))
      : Rational.zero;

  // ── السيولة ───────────────────────────────────────────────────
  int? firstNeg;
  Decimal peakGap = Decimal.zero;
  for (final r in rows) {
    if (r.isCashNegative) {
      firstNeg ??= r.month;
      final gap = -r.cumulativeCash;
      if (gap > peakGap) peakGap = gap;
    }
  }
  final runway = Decimal.fromInt(firstNeg ?? horizon);

  // ── اختبار الإجهاد ───────────────────────────────────────────
  final stress = _stressTest(bepUnitsR, avgUnitsR);

  final warnings = _capacityWarnings(inp, ifuExitYear)..addAll(irrWarnings);

  return FinancialOutputs(
    engineVersion: engineVersion,
    inputsHash: inputsHash(inp.toJson()),
    country: inp.country,
    currency: inp.currency,
    horizonMonths: horizon,
    discountRateAnnual: inp.discountRateAnnual,
    npv: npvAtDefault,
    npvByRate: discountRows,
    irr: irr,
    irrNote: irrNote,
    paybackMonth: payback,
    bepUnitsMonth: q2r(bepUnitsR),
    bepValueMonth: q2r(bepValueR),
    safetyMarginPct: q2r(marginR),
    stress: stress,
    dscrMin: dscrMin == null ? null : q4r(dscrMin),
    grossMarginPct: q2r(grossMarginR),
    runwayMonths: q2(runway),
    firstCashNegativeMonth: firstNeg,
    peakFundingGap: q2(peakGap),
    initialCapex: q2r(initialNeedR),
    workingCapitalNeed: q2r(inp.workingCapital.needs(fixedMonthlyR)),
    ifuExitYear: ifuExitYear,
    monthly: rows,
    warnings: warnings,
  );
}

Decimal _npvAt(Decimal rate, Rational initialNeedR, List<MonthlyRow> rows) {
  var npv = -initialNeedR;
  for (final r in rows) {
    final factor = _discountFactor(rate, r.month).toRational();
    npv += (r.ebitda - r.tax).toRational() * factor;
  }
  return q2r(npv);
}
