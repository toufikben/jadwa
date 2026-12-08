/// اختبار التطابق الذهبي لمحرّك Dart مقابل محرّك Python المرجعي.
///
/// القاعدة: كل قيمة نقدية تُقارن بتحمّل ≤ 0.02 دج (أو تطابق تام)،
/// IRR بتحمّل 1e-6، DSCR بتطابق 4 منازل، والتحذيرات بالرمز والسياق
/// والرسالة العربية **والترتيب**.
///
/// ما لا يُقارن عمداً في هذه الجولة (لم يُنقل بعد / غير محفوظ في الذهبي):
/// scenarios، monte_carlo، sensitivity، npv_by_rate، stress، safety_margin_pct،
/// engine_version.
library;

import 'dart:convert';
import 'dart:io';

import 'package:decimal/decimal.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:jadwa/src/engine/calc.dart';
import 'package:jadwa/src/engine/canonical.dart';
import 'package:jadwa/src/engine/models.dart';

const List<String> _cases = [
  'case_bakery_blida.dz.json',
  'case_cafe_oran.dz.json',
  'case_print_algiers.dz.json',
];

String _goldenPath(String name) {
  // `flutter test` يعمل من جذر `apps/mobile`.
  for (final candidate in ['../../data/golden/$name', 'data/golden/$name']) {
    if (File(candidate).existsSync()) return candidate;
  }
  throw StateError(
      'ملف ذهبي غير موجود: $name (cwd=${Directory.current.path})');
}

Decimal _dec(dynamic v) => Decimal.parse(v.toString());

/// مقارنة نقدية بتحمّل 0.02 دج.
void _money(Decimal actual, dynamic expected, String label) {
  final e = _dec(expected);
  final diff = (actual - e).abs();
  expect(diff.compareTo(Decimal.parse('0.02')) <= 0, isTrue,
      reason: '$label: actual=$actual expected=$e diff=$diff');
}

void main() {
  for (final name in _cases) {
    group(name, () {
      late Map<String, dynamic> golden;
      late Map<String, dynamic> rawInputs;
      late Map<String, dynamic> exp;
      late FinancialOutputs out;

      setUpAll(() {
        golden = jsonDecode(File(_goldenPath(name)).readAsStringSync())
            as Map<String, dynamic>;
        rawInputs = Map<String, dynamic>.from(golden['inputs'] as Map);
        exp = Map<String, dynamic>.from(golden['expected'] as Map);
        out = compute(FinancialInputs.fromJson(rawInputs));
      });

      test('inputs_hash يطابق البصمة القانونية للمدخلات الخام', () {
        expect(inputsHash(rawInputs), exp['inputs_hash']);
      });

      test('السكالرات تطابق الذهبي', () {
        _money(out.npv, exp['npv'], 'npv');
        _money(out.bepUnitsMonth, exp['bep_units_month'], 'bep_units_month');
        _money(out.bepValueMonth, exp['bep_value_month'], 'bep_value_month');
        _money(out.grossMarginPct, exp['gross_margin_pct'], 'gross_margin_pct');
        _money(out.runwayMonths, exp['runway_months'], 'runway_months');
        _money(out.peakFundingGap, exp['peak_funding_gap'], 'peak_funding_gap');
        _money(out.initialCapex, exp['initial_capex'], 'initial_capex');
        _money(out.workingCapitalNeed, exp['working_capital_need'],
            'working_capital_need');

        expect(out.firstCashNegativeMonth, exp['first_cash_negative_month'],
            reason: 'first_cash_negative_month');
        expect(out.paybackMonth, exp['payback_month'], reason: 'payback_month');
        expect(out.ifuExitYear, exp['ifu_exit_year'], reason: 'ifu_exit_year');
        expect(out.irrNote, exp['irr_note'], reason: 'irr_note');
      });

      test('IRR يطابق بتحمّل 1e-6', () {
        if (exp['irr'] == null) {
          expect(out.irr, isNull);
          return;
        }
        final e = _dec(exp['irr']);
        final diff = (out.irr! - e).abs();
        expect(diff.compareTo(Decimal.parse('0.000001')) <= 0, isTrue,
            reason: 'irr: actual=${out.irr} expected=$e diff=$diff');
      });

      test('DSCR يطابق أربع منازل', () {
        if (exp['dscr_min'] == null) {
          expect(out.dscrMin, isNull);
          return;
        }
        expect(out.dscrMin, _dec(exp['dscr_min']));
      });

      test('العيّنة الشهرية (m1/m12/m_last) تطابق', () {
        final sample = exp['monthly_sample'] as Map<String, dynamic>;
        for (final entry in sample.entries) {
          final s = entry.value as Map<String, dynamic>;
          final month = s['month'] as int;
          final row = out.monthly[month - 1];
          final tag = '${entry.key}(m$month)';
          expect(row.month, month, reason: tag);
          _money(row.units, s['units'], '$tag.units');
          _money(row.revenue, s['revenue'], '$tag.revenue');
          _money(row.cogs, s['cogs'], '$tag.cogs');
          _money(row.opex, s['opex'], '$tag.opex');
          _money(row.ebitda, s['ebitda'], '$tag.ebitda');
          _money(row.tax, s['tax'], '$tag.tax');
          _money(row.debtService, s['debt_service'], '$tag.debt_service');
          _money(row.cumulativeCash, s['cumulative_cash'],
              '$tag.cumulative_cash');
        }
      });

      test('مجاميع الأفق تطابق', () {
        final totals = exp['totals'] as Map<String, dynamic>;
        var revenue = Decimal.zero;
        var ebitda = Decimal.zero;
        var tax = Decimal.zero;
        var debt = Decimal.zero;
        for (final r in out.monthly) {
          revenue += r.revenue;
          ebitda += r.ebitda;
          tax += r.tax;
          debt += r.debtService;
        }
        _money(revenue, totals['revenue_sum'], 'totals.revenue_sum');
        _money(ebitda, totals['ebitda_sum'], 'totals.ebitda_sum');
        _money(tax, totals['tax_sum'], 'totals.tax_sum');
        _money(debt, totals['debt_service_sum'], 'totals.debt_service_sum');
      });

      test('التحذيرات: الرمز والسياق والرسالة والترتيب', () {
        final expectedWarnings = exp['warnings'] as List<dynamic>;
        expect(out.warnings.length, expectedWarnings.length,
            reason: 'عدد التحذيرات');
        for (var i = 0; i < expectedWarnings.length; i++) {
          final e = expectedWarnings[i] as Map<String, dynamic>;
          final a = out.warnings[i];
          final tag = 'warnings[$i] ${e['code']}';
          expect(a.code, e['code'], reason: '$tag.code');
          expect(a.severity, e['severity'], reason: '$tag.severity');
          expect(a.field, e['field'], reason: '$tag.field');
          expect(a.messageAr, e['message_ar'], reason: '$tag.message_ar');
        }
      });
    });
  }
}
