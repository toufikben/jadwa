/// مدخلات المحرّك — منقولة من نماذج Pydantic في `fe_engine/inputs.py`.
///
/// لا منطق حساب هنا إلا مشتقات بسيطة (subtotal, monthly…) تماماً كما في
/// بايثون. التحقق (validation) مطابق في قواعده ويرمي [ArgumentError].
library;

import 'package:decimal/decimal.dart';
import 'package:rational/rational.dart';

import 'money.dart';

Decimal _dec(Object? v, String field) {
  if (v == null) throw FormatException('missing decimal field: $field');
  if (v is String) return Decimal.parse(v);
  if (v is num) return Decimal.parse(v.toString());
  throw FormatException('field $field: expected decimal-string, got $v');
}

int _int(Object? v, String field) {
  if (v == null) throw FormatException('missing int field: $field');
  if (v is int) return v;
  if (v is num && v == v.roundToDouble()) return v.toInt();
  if (v is String) return int.parse(v);
  throw FormatException('field $field: expected int, got $v');
}

bool _bool(Object? v, String field) {
  if (v is bool) return v;
  throw FormatException('field $field: expected bool, got $v');
}

Map<String, dynamic> _map(Object? v, String field) {
  if (v is Map) return Map<String, dynamic>.from(v);
  throw FormatException('field $field: expected object, got $v');
}

List<dynamic> _list(Object? v, String field) {
  if (v is List) return v;
  throw FormatException('field $field: expected list, got $v');
}

// ══ رأس المال ═════════════════════════════════════════════════════════

class Capex {
  final Decimal equipment;
  final Decimal fitOut;
  final Decimal vehicles;
  final Decimal permits;
  final int depositMonths;
  final Decimal contingencyPct;
  final int equipmentLifeYears;
  final int fitOutLifeYears;
  final int vehiclesLifeYears;

  Capex({
    required this.equipment,
    required this.fitOut,
    required this.vehicles,
    required this.permits,
    this.depositMonths = 0,
    Decimal? contingencyPct,
    this.equipmentLifeYears = 5,
    this.fitOutLifeYears = 10,
    this.vehiclesLifeYears = 5,
  }) : contingencyPct = contingencyPct ?? Decimal.parse('0.10');

  factory Capex.fromJson(Map<String, dynamic> j) => Capex(
        equipment: _dec(j['equipment'], 'capex.equipment'),
        fitOut: _dec(j['fit_out'], 'capex.fit_out'),
        vehicles: _dec(j['vehicles'], 'capex.vehicles'),
        permits: _dec(j['permits'], 'capex.permits'),
        depositMonths: _int(j['deposit_months'] ?? 0, 'capex.deposit_months'),
        contingencyPct:
            _dec(j['contingency_pct'] ?? '0.10', 'capex.contingency_pct'),
        equipmentLifeYears:
            _int(j['equipment_life_years'] ?? 5, 'capex.equipment_life_years'),
        fitOutLifeYears:
            _int(j['fit_out_life_years'] ?? 10, 'capex.fit_out_life_years'),
        vehiclesLifeYears:
            _int(j['vehicles_life_years'] ?? 5, 'capex.vehicles_life_years'),
      );

  Map<String, dynamic> toJson() => {
        'equipment': equipment.toString(),
        'fit_out': fitOut.toString(),
        'vehicles': vehicles.toString(),
        'permits': permits.toString(),
        'deposit_months': depositMonths,
        'contingency_pct': contingencyPct.toString(),
        'equipment_life_years': equipmentLifeYears,
        'fit_out_life_years': fitOutLifeYears,
        'vehicles_life_years': vehiclesLifeYears,
      };

  Decimal get subtotal => equipment + fitOut + vehicles + permits;

  Decimal total(Decimal rentMonth) =>
      (subtotal + rentMonth * Decimal.fromInt(depositMonths)) *
      (Decimal.one + contingencyPct);

  /// الاهتلاك السنوي الكامل الدقة — لا تُقرَّب قبل القسمة على 12.
  Rational get annualDepreciationRational {
    var dep = Rational.zero;
    if (equipmentLifeYears > 0) {
      dep += equipment.toRational() / Rational(BigInt.from(equipmentLifeYears));
    }
    if (fitOutLifeYears > 0) {
      dep += fitOut.toRational() / Rational(BigInt.from(fitOutLifeYears));
    }
    if (vehiclesLifeYears > 0) {
      dep += vehicles.toRational() / Rational(BigInt.from(vehiclesLifeYears));
    }
    return dep;
  }

  Rational get monthlyDepreciation =>
      annualDepreciationRational / Rational(BigInt.from(12));
}

class WorkingCapital {
  final Decimal initialStock;
  final int receivableDays;
  final int payableDays;
  final int cashBufferMonths;

  WorkingCapital({
    Decimal? initialStock,
    this.receivableDays = 0,
    this.payableDays = 0,
    this.cashBufferMonths = 0,
  }) : initialStock = initialStock ?? Decimal.zero;

  factory WorkingCapital.fromJson(Map<String, dynamic> j) => WorkingCapital(
        initialStock: _dec(j['initial_stock'] ?? '0', 'working_capital.initial_stock'),
        receivableDays: _int(j['receivable_days'] ?? 0, 'working_capital.receivable_days'),
        payableDays: _int(j['payable_days'] ?? 0, 'working_capital.payable_days'),
        cashBufferMonths:
            _int(j['cash_buffer_months'] ?? 0, 'working_capital.cash_buffer_months'),
      );

  Map<String, dynamic> toJson() => {
        'initial_stock': initialStock.toString(),
        'receivable_days': receivableDays,
        'payable_days': payableDays,
        'cash_buffer_months': cashBufferMonths,
      };

  Rational needs(Rational monthlyOpex) =>
      initialStock.toRational() +
      monthlyOpex * Rational(BigInt.from(cashBufferMonths));
}

class OpexFixed {
  final Decimal rentMonth;
  final Decimal salariesMonth;
  final Decimal utilitiesMonth;
  final Decimal insuranceYear;
  final Decimal adminMonth;
  final Decimal otherMonth;

  OpexFixed({
    Decimal? rentMonth,
    Decimal? salariesMonth,
    Decimal? utilitiesMonth,
    Decimal? insuranceYear,
    Decimal? adminMonth,
    Decimal? otherMonth,
  })  : rentMonth = rentMonth ?? Decimal.zero,
        salariesMonth = salariesMonth ?? Decimal.zero,
        utilitiesMonth = utilitiesMonth ?? Decimal.zero,
        insuranceYear = insuranceYear ?? Decimal.zero,
        adminMonth = adminMonth ?? Decimal.zero,
        otherMonth = otherMonth ?? Decimal.zero;

  factory OpexFixed.fromJson(Map<String, dynamic> j) => OpexFixed(
        rentMonth: _dec(j['rent_month'] ?? '0', 'opex_fixed.rent_month'),
        salariesMonth: _dec(j['salaries_month'] ?? '0', 'opex_fixed.salaries_month'),
        utilitiesMonth: _dec(j['utilities_month'] ?? '0', 'opex_fixed.utilities_month'),
        insuranceYear: _dec(j['insurance_year'] ?? '0', 'opex_fixed.insurance_year'),
        adminMonth: _dec(j['admin_month'] ?? '0', 'opex_fixed.admin_month'),
        otherMonth: _dec(j['other_month'] ?? '0', 'opex_fixed.other_month'),
      );

  Map<String, dynamic> toJson() => {
        'rent_month': rentMonth.toString(),
        'salaries_month': salariesMonth.toString(),
        'utilities_month': utilitiesMonth.toString(),
        'insurance_year': insuranceYear.toString(),
        'admin_month': adminMonth.toString(),
        'other_month': otherMonth.toString(),
      };

  Rational get monthlyWithoutSocial =>
      rentMonth.toRational() +
      salariesMonth.toRational() +
      utilitiesMonth.toRational() +
      adminMonth.toRational() +
      otherMonth.toRational() +
      insuranceYear.toRational() / Rational(BigInt.from(12));

  Rational monthly(Decimal cnasEmployerPct) =>
      monthlyWithoutSocial +
      salariesMonth.toRational() * cnasEmployerPct.toRational();

  Rational employerSocialMonth(Decimal cnasEmployerPct) =>
      salariesMonth.toRational() * cnasEmployerPct.toRational();
}

class OpexVariable {
  final Decimal unitCost;
  final Decimal packagingUnit;
  final Decimal deliveryUnit;
  final Decimal commissionPct;

  OpexVariable({
    Decimal? unitCost,
    Decimal? packagingUnit,
    Decimal? deliveryUnit,
    Decimal? commissionPct,
  })  : unitCost = unitCost ?? Decimal.zero,
        packagingUnit = packagingUnit ?? Decimal.zero,
        deliveryUnit = deliveryUnit ?? Decimal.zero,
        commissionPct = commissionPct ?? Decimal.zero;

  factory OpexVariable.fromJson(Map<String, dynamic> j) => OpexVariable(
        unitCost: _dec(j['unit_cost'] ?? '0', 'opex_variable.unit_cost'),
        packagingUnit: _dec(j['packaging_unit'] ?? '0', 'opex_variable.packaging_unit'),
        deliveryUnit: _dec(j['delivery_unit'] ?? '0', 'opex_variable.delivery_unit'),
        commissionPct: _dec(j['commission_pct'] ?? '0', 'opex_variable.commission_pct'),
      );

  Map<String, dynamic> toJson() => {
        'unit_cost': unitCost.toString(),
        'packaging_unit': packagingUnit.toString(),
        'delivery_unit': deliveryUnit.toString(),
        'commission_pct': commissionPct.toString(),
      };

  Decimal unitVariableCost(Decimal pricePerUnit) =>
      unitCost + packagingUnit + deliveryUnit + pricePerUnit * commissionPct;

  Decimal get unitCogs => unitCost + packagingUnit + deliveryUnit;
}

class Revenue {
  final Decimal pricePerUnit;
  final Decimal unitsMonth1;
  final Decimal growthPctMonth;
  final int maturityMonth;
  final List<Decimal> seasonality;
  final String unitLabel;
  final int workingDaysMonth;

  Revenue({
    required this.pricePerUnit,
    required this.unitsMonth1,
    Decimal? growthPctMonth,
    this.maturityMonth = 12,
    List<Decimal>? seasonality,
    this.unitLabel = 'وحدة',
    this.workingDaysMonth = 30,
  })  : growthPctMonth = growthPctMonth ?? Decimal.parse('0.05'),
        seasonality = seasonality ??
            List<Decimal>.filled(12, Decimal.one, growable: false);

  factory Revenue.fromJson(Map<String, dynamic> j) {
    final rawSeason = j['seasonality'];
    final seasonality = rawSeason == null
        ? List<Decimal>.filled(12, Decimal.one, growable: false)
        : [
            for (final s in _list(rawSeason, 'revenue.seasonality'))
              _dec(s, 'revenue.seasonality[]'),
          ];
    if (seasonality.length != 12) {
      throw const FormatException('seasonality يجب أن تحتوي 12 قيمة');
    }
    return Revenue(
      pricePerUnit: _dec(j['price_per_unit'], 'revenue.price_per_unit'),
      unitsMonth1: _dec(j['units_month_1'], 'revenue.units_month_1'),
      growthPctMonth: j['growth_pct_month'] == null
          ? null
          : _dec(j['growth_pct_month'], 'revenue.growth_pct_month'),
      maturityMonth: _int(j['maturity_month'] ?? 12, 'revenue.maturity_month'),
      seasonality: seasonality,
      unitLabel: (j['unit_label'] as String?) ?? 'وحدة',
      workingDaysMonth:
          _int(j['working_days_month'] ?? 30, 'revenue.working_days_month'),
    );
  }

  Map<String, dynamic> toJson() => {
        'price_per_unit': pricePerUnit.toString(),
        'units_month_1': unitsMonth1.toString(),
        'growth_pct_month': growthPctMonth.toString(),
        'maturity_month': maturityMonth,
        'seasonality': [for (final s in seasonality) s.toString()],
        'unit_label': unitLabel,
        'working_days_month': workingDaysMonth,
      };
}

// ══ التمويل ═══════════════════════════════════════════════════════════

class Financing {
  final Decimal ownEquity;
  final Decimal loanPrincipal;
  final Decimal annualRate;
  final int termMonths;
  final int graceMonths;
  final String dayCount;
  final Decimal softLoanPrincipal;
  final Decimal softLoanAnnualRate;
  final int softLoanTermMonths;
  final int softLoanGraceMonths;
  final Decimal bankRateSubsidyPct;

  Financing({
    Decimal? ownEquity,
    Decimal? loanPrincipal,
    Decimal? annualRate,
    this.termMonths = 0,
    this.graceMonths = 0,
    this.dayCount = 'ACT/365',
    Decimal? softLoanPrincipal,
    Decimal? softLoanAnnualRate,
    this.softLoanTermMonths = 60,
    this.softLoanGraceMonths = 18,
    Decimal? bankRateSubsidyPct,
  })  : ownEquity = ownEquity ?? Decimal.zero,
        loanPrincipal = loanPrincipal ?? Decimal.zero,
        annualRate = annualRate ?? Decimal.zero,
        softLoanPrincipal = softLoanPrincipal ?? Decimal.zero,
        softLoanAnnualRate = softLoanAnnualRate ?? Decimal.zero,
        bankRateSubsidyPct = bankRateSubsidyPct ?? Decimal.zero {
    if (termMonths > 0 && graceMonths >= termMonths) {
      throw ArgumentError(
          'الإمهال لا يجوز أن يساوي مدة القرض أو يتجاوزها — لا يوجد سداد للأصل داخل المدة (قرض بالون غير مدعوم)');
    }
    if (this.loanPrincipal > Decimal.zero && termMonths == 0) {
      throw ArgumentError('قرض بمبلغ موجب يحتاج مدة');
    }
    if (this.softLoanPrincipal > Decimal.zero && softLoanTermMonths == 0) {
      throw ArgumentError('القرض الميسّر بمبلغ موجب يحتاج مدة');
    }
    if (this.softLoanPrincipal > Decimal.zero &&
        softLoanGraceMonths >= softLoanTermMonths) {
      throw ArgumentError(
          'إمهال القرض الميسّر لا يجوز أن يساوي مدّته أو يتجاوزها — لا يوجد سداد للأصل داخل المدة (قرض بالون غير مدعوم)');
    }
    if (!const ['ACT/360', 'ACT/365', '30E/360'].contains(dayCount)) {
      throw ArgumentError('day_count غير معروف: $dayCount');
    }
  }

  factory Financing.fromJson(Map<String, dynamic> j) => Financing(
        ownEquity: _dec(j['own_equity'] ?? '0', 'financing.own_equity'),
        loanPrincipal: _dec(j['loan_principal'] ?? '0', 'financing.loan_principal'),
        annualRate: j['annual_rate'] == null ? Decimal.zero : _dec(j['annual_rate'], 'financing.annual_rate'),
        termMonths: _int(j['term_months'] ?? 0, 'financing.term_months'),
        graceMonths: _int(j['grace_months'] ?? 0, 'financing.grace_months'),
        dayCount: (j['day_count'] as String?) ?? 'ACT/365',
        softLoanPrincipal:
            _dec(j['soft_loan_principal'] ?? '0', 'financing.soft_loan_principal'),
        softLoanAnnualRate: _dec(
            j['soft_loan_annual_rate'] ?? '0', 'financing.soft_loan_annual_rate'),
        softLoanTermMonths:
            _int(j['soft_loan_term_months'] ?? 60, 'financing.soft_loan_term_months'),
        softLoanGraceMonths: _int(
            j['soft_loan_grace_months'] ?? 18, 'financing.soft_loan_grace_months'),
        bankRateSubsidyPct: _dec(
            j['bank_rate_subsidy_pct'] ?? '0', 'financing.bank_rate_subsidy_pct'),
      );

  Map<String, dynamic> toJson() => {
        'own_equity': ownEquity.toString(),
        'loan_principal': loanPrincipal.toString(),
        'annual_rate': annualRate.toString(),
        'term_months': termMonths,
        'grace_months': graceMonths,
        'day_count': dayCount,
        'soft_loan_principal': softLoanPrincipal.toString(),
        'soft_loan_annual_rate': softLoanAnnualRate.toString(),
        'soft_loan_term_months': softLoanTermMonths,
        'soft_loan_grace_months': softLoanGraceMonths,
        'bank_rate_subsidy_pct': bankRateSubsidyPct.toString(),
      };

  Decimal get effectiveBankRate => annualRate * (Decimal.one - bankRateSubsidyPct);

  Decimal get totalFunding => ownEquity + loanPrincipal + softLoanPrincipal;
}

// ══ الضرائب ═══════════════════════════════════════════════════════════

class TaxRegime {
  final String regime; // ifu | ibs | exempt
  final String activityKind;
  final bool ifuEligible;
  final Decimal ifuRate;
  final Decimal ifuCeiling;
  final Decimal ifuMinimumAnnual;
  final Decimal ibsRate;
  final Decimal ibsMinimumAnnual;
  final Decimal vatRate;
  final bool vatRegistered;
  final String amountsAre; // TTC | HT
  final Decimal cnasEmployerPct;
  final Decimal casnosAnnual;
  final bool casnosInOpex;
  final int taxExemptionMonths;
  final bool exemptionKeepsMinimum;

  TaxRegime({
    this.regime = 'ifu',
    this.activityKind = 'goods_trade',
    this.ifuEligible = true,
    Decimal? ifuRate,
    Decimal? ifuCeiling,
    Decimal? ifuMinimumAnnual,
    Decimal? ibsRate,
    Decimal? ibsMinimumAnnual,
    Decimal? vatRate,
    this.vatRegistered = false,
    this.amountsAre = 'TTC',
    Decimal? cnasEmployerPct,
    Decimal? casnosAnnual,
    this.casnosInOpex = true,
    this.taxExemptionMonths = 0,
    this.exemptionKeepsMinimum = true,
  })  : ifuRate = ifuRate ?? Decimal.parse('0.05'),
        ifuCeiling = ifuCeiling ?? Decimal.fromInt(8000000),
        ifuMinimumAnnual = ifuMinimumAnnual ?? Decimal.fromInt(30000),
        ibsRate = ibsRate ?? Decimal.parse('0.26'),
        ibsMinimumAnnual = ibsMinimumAnnual ?? Decimal.fromInt(10000),
        vatRate = vatRate ?? Decimal.parse('0.19'),
        cnasEmployerPct = cnasEmployerPct ?? Decimal.parse('0.26'),
        casnosAnnual = casnosAnnual ?? Decimal.fromInt(43200) {
    if (regime == 'ifu' && !ifuEligible) {
      throw ArgumentError(
          'هذا النشاط مستثنى من IFU قانوناً (Art. 282ter CIDTA). '
          "اختر regime='ibs' — النظام الحقيقي إجباري، لا اختياري.");
    }
    if (!const ['TTC', 'HT'].contains(amountsAre)) {
      throw ArgumentError('amounts_are يجب أن تكون TTC أو HT');
    }
    if (!const ['ifu', 'ibs', 'exempt'].contains(regime)) {
      throw ArgumentError('regime غير معروف: $regime');
    }
  }

  factory TaxRegime.fromJson(Map<String, dynamic> j) => TaxRegime(
        regime: (j['regime'] as String?) ?? 'ifu',
        activityKind: (j['activity_kind'] as String?) ?? 'goods_trade',
        ifuEligible: j['ifu_eligible'] == null ? true : _bool(j['ifu_eligible'], 'tax.ifu_eligible'),
        ifuRate: j['ifu_rate'] == null ? null : _dec(j['ifu_rate'], 'tax.ifu_rate'),
        ifuCeiling: j['ifu_ceiling'] == null ? null : _dec(j['ifu_ceiling'], 'tax.ifu_ceiling'),
        ifuMinimumAnnual: j['ifu_minimum_annual'] == null
            ? null
            : _dec(j['ifu_minimum_annual'], 'tax.ifu_minimum_annual'),
        ibsRate: j['ibs_rate'] == null ? null : _dec(j['ibs_rate'], 'tax.ibs_rate'),
        ibsMinimumAnnual: j['ibs_minimum_annual'] == null
            ? null
            : _dec(j['ibs_minimum_annual'], 'tax.ibs_minimum_annual'),
        vatRate: j['vat_rate'] == null ? null : _dec(j['vat_rate'], 'tax.vat_rate'),
        vatRegistered: j['vat_registered'] == null ? false : _bool(j['vat_registered'], 'tax.vat_registered'),
        amountsAre: (j['amounts_are'] as String?) ?? 'TTC',
        cnasEmployerPct: j['cnas_employer_pct'] == null
            ? null
            : _dec(j['cnas_employer_pct'], 'tax.cnas_employer_pct'),
        casnosAnnual: j['casnos_annual'] == null ? null : _dec(j['casnos_annual'], 'tax.casnos_annual'),
        casnosInOpex: j['casnos_in_opex'] == null ? true : _bool(j['casnos_in_opex'], 'tax.casnos_in_opex'),
        taxExemptionMonths: _int(j['tax_exemption_months'] ?? 0, 'tax.tax_exemption_months'),
        exemptionKeepsMinimum: j['exemption_keeps_minimum'] == null
            ? true
            : _bool(j['exemption_keeps_minimum'], 'tax.exemption_keeps_minimum'),
      );

  Map<String, dynamic> toJson() => {
        'regime': regime,
        'activity_kind': activityKind,
        'ifu_eligible': ifuEligible,
        'ifu_rate': ifuRate.toString(),
        'ifu_ceiling': ifuCeiling.toString(),
        'ifu_minimum_annual': ifuMinimumAnnual.toString(),
        'ibs_rate': ibsRate.toString(),
        'ibs_minimum_annual': ibsMinimumAnnual.toString(),
        'vat_rate': vatRate.toString(),
        'vat_registered': vatRegistered,
        'amounts_are': amountsAre,
        'cnas_employer_pct': cnasEmployerPct.toString(),
        'casnos_annual': casnosAnnual.toString(),
        'casnos_in_opex': casnosInOpex,
        'tax_exemption_months': taxExemptionMonths,
        'exemption_keeps_minimum': exemptionKeepsMinimum,
      };
}

// ══ السيناريوهات والحساسية ═════════════════════════════════════════════

class ScenarioAssumptions {
  final Decimal pessimisticDemandPct;
  final Decimal pessimisticPricePct;
  final Decimal pessimisticCostPct;
  final Decimal optimisticDemandPct;
  final Decimal optimisticPricePct;
  final Decimal optimisticCostPct;

  ScenarioAssumptions({
    Decimal? pessimisticDemandPct,
    Decimal? pessimisticPricePct,
    Decimal? pessimisticCostPct,
    Decimal? optimisticDemandPct,
    Decimal? optimisticPricePct,
    Decimal? optimisticCostPct,
  })  : pessimisticDemandPct = pessimisticDemandPct ?? Decimal.parse('-0.40'),
        pessimisticPricePct = pessimisticPricePct ?? Decimal.parse('-0.10'),
        pessimisticCostPct = pessimisticCostPct ?? Decimal.parse('0.15'),
        optimisticDemandPct = optimisticDemandPct ?? Decimal.parse('0.30'),
        optimisticPricePct = optimisticPricePct ?? Decimal.parse('0.05'),
        optimisticCostPct = optimisticCostPct ?? Decimal.zero;

  factory ScenarioAssumptions.fromJson(Map<String, dynamic> j) =>
      ScenarioAssumptions(
        pessimisticDemandPct:
            _dec(j['pessimistic_demand_pct'] ?? '-0.40', 'scenarios.pessimistic_demand_pct'),
        pessimisticPricePct:
            _dec(j['pessimistic_price_pct'] ?? '-0.10', 'scenarios.pessimistic_price_pct'),
        pessimisticCostPct:
            _dec(j['pessimistic_cost_pct'] ?? '0.15', 'scenarios.pessimistic_cost_pct'),
        optimisticDemandPct:
            _dec(j['optimistic_demand_pct'] ?? '0.30', 'scenarios.optimistic_demand_pct'),
        optimisticPricePct:
            _dec(j['optimistic_price_pct'] ?? '0.05', 'scenarios.optimistic_price_pct'),
        optimisticCostPct:
            _dec(j['optimistic_cost_pct'] ?? '0', 'scenarios.optimistic_cost_pct'),
      );

  Map<String, dynamic> toJson() => {
        'pessimistic_demand_pct': pessimisticDemandPct.toString(),
        'pessimistic_price_pct': pessimisticPricePct.toString(),
        'pessimistic_cost_pct': pessimisticCostPct.toString(),
        'optimistic_demand_pct': optimisticDemandPct.toString(),
        'optimistic_price_pct': optimisticPricePct.toString(),
        'optimistic_cost_pct': optimisticCostPct.toString(),
      };
}

class SensitivityAssumptions {
  final Decimal deltaPct;
  SensitivityAssumptions({Decimal? deltaPct})
      : deltaPct = deltaPct ?? Decimal.parse('0.20');

  factory SensitivityAssumptions.fromJson(Map<String, dynamic> j) =>
      SensitivityAssumptions(
        deltaPct: j['delta_pct'] == null
            ? Decimal.parse('0.20')
            : _dec(j['delta_pct'], 'sensitivity.delta_pct'),
      );

  Map<String, dynamic> toJson() => {'delta_pct': deltaPct.toString()};
}

// ══ المدخلات الكاملة ══════════════════════════════════════════════════

class FinancialInputs {
  final String schemaVersion;
  final String country;
  final String currency;
  final int horizonMonths;
  final Decimal discountRateAnnual;
  final int rampUpMonths;
  final Capex capex;
  final WorkingCapital workingCapital;
  final OpexFixed opexFixed;
  final OpexVariable opexVariable;
  final Revenue revenue;
  final Financing financing;
  final TaxRegime tax;
  final ScenarioAssumptions scenarios;
  final SensitivityAssumptions sensitivity;
  final Decimal ownerDrawMonth;

  FinancialInputs({
    this.schemaVersion = '2.0.0',
    this.country = 'DZ',
    this.currency = 'DZD',
    this.horizonMonths = 60,
    Decimal? discountRateAnnual,
    this.rampUpMonths = 3,
    required this.capex,
    WorkingCapital? workingCapital,
    required this.opexFixed,
    required this.opexVariable,
    required this.revenue,
    required this.financing,
    required this.tax,
    ScenarioAssumptions? scenarios,
    SensitivityAssumptions? sensitivity,
    Decimal? ownerDrawMonth,
  })  : discountRateAnnual = discountRateAnnual ?? Decimal.parse('0.0574'),
        workingCapital = workingCapital ?? WorkingCapital(),
        scenarios = scenarios ?? ScenarioAssumptions(),
        sensitivity = sensitivity ?? SensitivityAssumptions(),
        ownerDrawMonth = ownerDrawMonth ?? Decimal.zero {
    if (revenue.pricePerUnit <= Decimal.zero &&
        revenue.unitsMonth1 > Decimal.zero) {
      throw ArgumentError('سعر بيع صفر مع وحدات موجبة — إيراد صفر بلا معنى');
    }
    if (tax.regime == 'ibs' &&
        tax.amountsAre == 'HT' &&
        !tax.vatRegistered) {
      throw ArgumentError(
          "مبالغ HT بلا تسجيل TVA تمثّل إيراداً غير مُصرَّح به. "
          "اختر amounts_are='TTC' أو vat_registered=true.");
    }
  }

  factory FinancialInputs.fromJson(Map<String, dynamic> j) => FinancialInputs(
        schemaVersion: (j['schema_version'] as String?) ?? '2.0.0',
        country: (j['country'] as String?) ?? 'DZ',
        currency: (j['currency'] as String?) ?? 'DZD',
        horizonMonths: _int(j['horizon_months'] ?? 60, 'horizon_months'),
        discountRateAnnual: j['discount_rate_annual'] == null
            ? null
            : _dec(j['discount_rate_annual'], 'discount_rate_annual'),
        rampUpMonths: _int(j['ramp_up_months'] ?? 3, 'ramp_up_months'),
        capex: Capex.fromJson(_map(j['capex'], 'capex')),
        workingCapital: j['working_capital'] == null
            ? null
            : WorkingCapital.fromJson(_map(j['working_capital'], 'working_capital')),
        opexFixed: OpexFixed.fromJson(_map(j['opex_fixed'], 'opex_fixed')),
        opexVariable: OpexVariable.fromJson(_map(j['opex_variable'], 'opex_variable')),
        revenue: Revenue.fromJson(_map(j['revenue'], 'revenue')),
        financing: Financing.fromJson(_map(j['financing'], 'financing')),
        tax: TaxRegime.fromJson(_map(j['tax'], 'tax')),
        scenarios: j['scenarios'] == null
            ? null
            : ScenarioAssumptions.fromJson(_map(j['scenarios'], 'scenarios')),
        sensitivity: j['sensitivity'] == null
            ? null
            : SensitivityAssumptions.fromJson(_map(j['sensitivity'], 'sensitivity')),
        ownerDrawMonth: j['owner_draw_month'] == null
            ? null
            : _dec(j['owner_draw_month'], 'owner_draw_month'),
      );

  Map<String, dynamic> toJson() => {
        'schema_version': schemaVersion,
        'country': country,
        'currency': currency,
        'horizon_months': horizonMonths,
        'discount_rate_annual': discountRateAnnual.toString(),
        'ramp_up_months': rampUpMonths,
        'capex': capex.toJson(),
        'working_capital': workingCapital.toJson(),
        'opex_fixed': opexFixed.toJson(),
        'opex_variable': opexVariable.toJson(),
        'revenue': revenue.toJson(),
        'financing': financing.toJson(),
        'tax': tax.toJson(),
        'scenarios': scenarios.toJson(),
        'sensitivity': sensitivity.toJson(),
        'owner_draw_month': ownerDrawMonth.toString(),
      };

  /// الحاجة النقدية الابتدائية — كاملة الدقة (كسور). الكَمّي يتم عند العرض.
  Rational get initialCashNeedRational {
    final capexTotal = capex.total(opexFixed.rentMonth).toRational();
    final wc = workingCapital
        .needs(opexFixed.monthly(tax.cnasEmployerPct));
    return capexTotal + wc;
  }

  Decimal get initialCashNeed =>
      q2r(initialCashNeedRational);

  /// الفجوة الابتدائية (لا تنقص عن صفر) — دقيقة.
  Rational get fundingGapAtStartRational {
    final gap = initialCashNeedRational -
        financing.totalFunding.toRational();
    return gap > Rational.zero ? gap : Rational.zero;
  }

  Decimal get fundingGapAtStart => q2r(fundingGapAtStartRational);
}
