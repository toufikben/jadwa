/// تحليل «ماذا لو» في طبقة الواجهة — سيناريوهات وحساسية.
///
/// الدلالات منقولة من المحرك المرجعي (`fe_engine/scenarios.py`
/// و`fe_engine/sensitivity.py`): السيناريوهات تُزيح الطلب/السعر/التكلفة
/// معاً، والحساسية تُحرّك متغيّراً واحداً ±delta (من المدخلات، افتراضياً
/// ±20%) وترتّب النتائج بأثرها على NPV.
///
/// التنفيذ هنا إعادةُ استدعاءٍ خالصة لـ `compute` على نسخ مُزاحة من
/// المدخلات — المحرك نفسه لا يتغيّر، فتبقى البصمة والمطابقة الذهبية كما هما.
/// (مونت كارلو غير منقول: يعتمد على تدفق عشوائي Python لا نظير له في Dart.)
library;

import 'package:decimal/decimal.dart';
import 'package:rational/rational.dart';

import '../engine/calc.dart';
import '../engine/models.dart';
import '../engine/money.dart';

class ScenarioView {
  final String key; // pessimistic | base | optimistic
  final String labelAr;
  final Decimal demandShift;
  final Decimal priceShift;
  final Decimal costShift;
  final Decimal npv;
  final Decimal? irr;
  final int? paybackMonth;
  final int? firstCashNegativeMonth;
  final Decimal peakFundingGap;
  final Decimal? dscrMin;

  const ScenarioView({
    required this.key,
    required this.labelAr,
    required this.demandShift,
    required this.priceShift,
    required this.costShift,
    required this.npv,
    required this.irr,
    required this.paybackMonth,
    required this.firstCashNegativeMonth,
    required this.peakFundingGap,
    required this.dscrMin,
  });
}

class SensitivityView {
  final String variable;
  final String labelAr;
  final Decimal npvLow;
  final Decimal npvHigh;
  final Decimal impact;
  final Decimal swingPct;
  final Decimal deltaPct;

  const SensitivityView({
    required this.variable,
    required this.labelAr,
    required this.npvLow,
    required this.npvHigh,
    required this.impact,
    required this.swingPct,
    required this.deltaPct,
  });
}

FinancialInputs _with(
  FinancialInputs inp, {
  Revenue? revenue,
  OpexVariable? opexVariable,
  OpexFixed? opexFixed,
  Decimal? discountRateAnnual,
}) =>
    FinancialInputs(
      schemaVersion: inp.schemaVersion,
      country: inp.country,
      currency: inp.currency,
      horizonMonths: inp.horizonMonths,
      discountRateAnnual: discountRateAnnual ?? inp.discountRateAnnual,
      rampUpMonths: inp.rampUpMonths,
      capex: inp.capex,
      workingCapital: inp.workingCapital,
      opexFixed: opexFixed ?? inp.opexFixed,
      opexVariable: opexVariable ?? inp.opexVariable,
      revenue: revenue ?? inp.revenue,
      financing: inp.financing,
      tax: inp.tax,
      scenarios: inp.scenarios,
      sensitivity: inp.sensitivity,
      ownerDrawMonth: inp.ownerDrawMonth,
    );

Revenue _rev(
  FinancialInputs inp, {
  Decimal? price,
  Decimal? units,
  Decimal? growth,
}) {
  final r = inp.revenue;
  return Revenue(
    pricePerUnit: price ?? r.pricePerUnit,
    unitsMonth1: units ?? r.unitsMonth1,
    growthPctMonth: growth ?? r.growthPctMonth,
    maturityMonth: r.maturityMonth,
    seasonality: r.seasonality,
    unitLabel: r.unitLabel,
    workingDaysMonth: r.workingDaysMonth,
  );
}

OpexVariable _var(
  FinancialInputs inp, {
  Decimal? unitCost,
  Decimal? packaging,
  Decimal? delivery,
}) {
  final v = inp.opexVariable;
  return OpexVariable(
    unitCost: unitCost ?? v.unitCost,
    packagingUnit: packaging ?? v.packagingUnit,
    deliveryUnit: delivery ?? v.deliveryUnit,
    commissionPct: v.commissionPct,
  );
}

OpexFixed _fix(
  FinancialInputs inp, {
  Decimal? rent,
  Decimal? salaries,
}) {
  final f = inp.opexFixed;
  return OpexFixed(
    rentMonth: rent ?? f.rentMonth,
    salariesMonth: salaries ?? f.salariesMonth,
    utilitiesMonth: f.utilitiesMonth,
    insuranceYear: f.insuranceYear,
    adminMonth: f.adminMonth,
    otherMonth: f.otherMonth,
  );
}

/// نسخة مُزاحة بشدّات سيناريو — مطابقة لـ Python `_shifted`.
FinancialInputs shiftedInputs(
  FinancialInputs inp, {
  required Decimal demand,
  required Decimal price,
  required Decimal cost,
}) {
  final one = Decimal.one;
  return _with(
    inp,
    revenue: _rev(
      inp,
      price: inp.revenue.pricePerUnit * (one + price),
      units: inp.revenue.unitsMonth1 * (one + demand),
    ),
    opexVariable: _var(
      inp,
      unitCost: inp.opexVariable.unitCost * (one + cost),
      packaging: inp.opexVariable.packagingUnit * (one + cost),
      delivery: inp.opexVariable.deliveryUnit * (one + cost),
    ),
  );
}

Decimal _abs(Decimal v) => v < Decimal.zero ? -v : v;

/// حكم لفظي حتمي من المخرجات فقط (لا «احتمال» مختلق):
/// severity ∈ good | warn | bad.
({String label, String severity}) verdictFor(FinancialOutputs o) {
  if (o.npv < Decimal.zero) {
    return (label: 'غير مجدٍ حسب أرقامك الحالية', severity: 'bad');
  }
  if (o.firstCashNegativeMonth != null) {
    return (label: 'مجدٍ لكنه يمرّ بعجز نقدي', severity: 'warn');
  }
  if (o.dscrMin != null && o.dscrMin! < Decimal.one) {
    return (label: 'مجدٍ لكن خدمة الدين ضاغطة', severity: 'warn');
  }
  return (label: 'مجدٍ حسب أرقامك', severity: 'good');
}

ScenarioView _scenarioRow(
  String key,
  String labelAr,
  Decimal demand,
  Decimal price,
  Decimal cost,
  FinancialOutputs out,
) =>
    ScenarioView(
      key: key,
      labelAr: labelAr,
      demandShift: demand,
      priceShift: price,
      costShift: cost,
      npv: out.npv,
      irr: out.irr,
      paybackMonth: out.paybackMonth,
      firstCashNegativeMonth: out.firstCashNegativeMonth,
      peakFundingGap: out.peakFundingGap,
      dscrMin: out.dscrMin,
    );

/// السيناريوهات الثلاثة بترتيب Python: متشائم، أساسي، متفائل.
List<ScenarioView> computeScenarios(FinancialInputs inp, FinancialOutputs base) {
  final s = inp.scenarios;
  return [
    _scenarioRow(
      'pessimistic',
      'المتشائم',
      s.pessimisticDemandPct,
      s.pessimisticPricePct,
      s.pessimisticCostPct,
      compute(shiftedInputs(
        inp,
        demand: s.pessimisticDemandPct,
        price: s.pessimisticPricePct,
        cost: s.pessimisticCostPct,
      )),
    ),
    _scenarioRow('base', 'الأساسي', Decimal.zero, Decimal.zero, Decimal.zero, base),
    _scenarioRow(
      'optimistic',
      'المتفائل',
      s.optimisticDemandPct,
      s.optimisticPricePct,
      s.optimisticCostPct,
      compute(shiftedInputs(
        inp,
        demand: s.optimisticDemandPct,
        price: s.optimisticPricePct,
        cost: s.optimisticCostPct,
      )),
    ),
  ];
}

/// تحليل الحساسية — سبعة متغيّرات عند ±delta، مرتّبة تنازلياً بالأثر.
List<SensitivityView> computeSensitivity(FinancialInputs inp, Decimal baseNpv) {
  final delta = inp.sensitivity.deltaPct;
  final lo = Decimal.one - delta;
  final hi = Decimal.one + delta;

  FinancialInputs priceInp(Decimal f) =>
      _with(inp, revenue: _rev(inp, price: inp.revenue.pricePerUnit * f));
  FinancialInputs demandInp(Decimal f) =>
      _with(inp, revenue: _rev(inp, units: inp.revenue.unitsMonth1 * f));
  FinancialInputs costInp(Decimal f) => _with(
        inp,
        opexVariable: _var(
          inp,
          unitCost: inp.opexVariable.unitCost * f,
          packaging: inp.opexVariable.packagingUnit * f,
          delivery: inp.opexVariable.deliveryUnit * f,
        ),
      );
  FinancialInputs rentInp(Decimal f) =>
      _with(inp, opexFixed: _fix(inp, rent: inp.opexFixed.rentMonth * f));
  FinancialInputs salariesInp(Decimal f) =>
      _with(inp, opexFixed: _fix(inp, salaries: inp.opexFixed.salariesMonth * f));
  FinancialInputs growthInp(Decimal f) => _with(inp,
      revenue: _rev(inp, growth: inp.revenue.growthPctMonth * f));
  FinancialInputs discountInp(Decimal f) =>
      _with(inp, discountRateAnnual: inp.discountRateAnnual * f);

  final candidates = <(String, String, FinancialInputs Function(Decimal))>[
    ('price_per_unit', 'سعر البيع', priceInp),
    ('units_month_1', 'الطلب (وحدات/شهر)', demandInp),
    ('unit_cost', 'تكلفة الوحدة', costInp),
    ('rent_month', 'الإيجار', rentInp),
    ('salaries_month', 'الأجور', salariesInp),
    ('growth_pct_month', 'معدّل النمو', growthInp),
    ('discount_rate_annual', 'معدّل الخصم', discountInp),
  ];

  final baseAbs = baseNpv != Decimal.zero ? _abs(baseNpv) : Decimal.one;
  final rows = <SensitivityView>[];
  for (final (key, label, builder) in candidates) {
    final npvLow = compute(builder(lo)).npv;
    final npvHigh = compute(builder(hi)).npv;
    final impact = _abs(npvHigh - npvLow);
    rows.add(SensitivityView(
      variable: key,
      labelAr: label,
      npvLow: q2(npvLow),
      npvHigh: q2(npvHigh),
      impact: q2(impact),
      swingPct: q2r(impact.toRational() /
          baseAbs.toRational() *
          Rational(BigInt.from(100))),
      deltaPct: delta,
    ));
  }
  rows.sort((a, b) => b.impact.compareTo(a.impact));
  return rows;
}
