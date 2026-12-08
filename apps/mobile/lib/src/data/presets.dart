import 'dart:convert';

import 'package:decimal/decimal.dart';
import 'package:flutter/services.dart' show rootBundle;

import '../engine/models.dart';

class Preset {
  final String key;
  final String title;
  final String description;
  final FinancialInputs inputs;

  /// مستند المدخلات الحرفي كما هو في الأصل (تبقى الكسور نصوصاً بنصّها)
  /// — منه تُحسب بصمة SHA-256 المطابقة للمحرّك المرجعي.
  final Map<String, dynamic> rawInputs;

  const Preset({
    required this.key,
    required this.title,
    required this.description,
    required this.inputs,
    required this.rawInputs,
  });
}

const List<String> presetKeys = ['bakery', 'cafe', 'print'];

Future<List<Preset>> loadPresets() async {
  final presets = <Preset>[];
  for (final key in presetKeys) {
    final raw = await rootBundle.loadString('assets/presets/$key.json');
    final j = jsonDecode(raw) as Map<String, dynamic>;
    presets.add(Preset(
      key: key,
      title: j['title'] as String,
      description: j['description'] as String,
      inputs:
          FinancialInputs.fromJson(Map<String, dynamic>.from(j['inputs'] as Map)),
      rawInputs: Map<String, dynamic>.from(j['inputs'] as Map),
    ));
  }
  return presets;
}

/// مشروع فارغ: كل القيم المالية صفر. الأرقام القانونية الافتراضية
/// (IFU 5%، IBS 26%، TVA 19%، CNAS 26%، CASNOS 43,200) من محرّك جدوى
/// المرجعي — ليست بيانات سوق، بل معاملات قانونية موثّقة في المنهجية.
FinancialInputs blankProject() {
  return FinancialInputs(
    horizonMonths: 60,
    rampUpMonths: 0,
    discountRateAnnual: Decimal.parse('0.0574'),
    capex: Capex(
      equipment: Decimal.zero,
      fitOut: Decimal.zero,
      vehicles: Decimal.zero,
      permits: Decimal.zero,
      depositMonths: 0,
      contingencyPct: Decimal.zero,
      equipmentLifeYears: 5,
      fitOutLifeYears: 10,
      vehiclesLifeYears: 5,
    ),
    workingCapital: WorkingCapital(),
    opexFixed: OpexFixed(),
    opexVariable: OpexVariable(),
    revenue: Revenue(
      pricePerUnit: Decimal.zero,
      unitsMonth1: Decimal.zero,
      growthPctMonth: Decimal.zero,
      maturityMonth: 12,
      seasonality: List<Decimal>.filled(12, Decimal.one, growable: false),
      unitLabel: 'وحدة',
      workingDaysMonth: 30,
    ),
    financing: Financing(termMonths: 0, graceMonths: 0),
    tax: TaxRegime(),
    scenarios: ScenarioAssumptions(),
    sensitivity: SensitivityAssumptions(),
    ownerDrawMonth: Decimal.zero,
  );
}
