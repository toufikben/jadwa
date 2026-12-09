import 'package:decimal/decimal.dart';
import 'package:flutter/material.dart';

import '../../engine/amortize.dart';
import '../../engine/models.dart';
import '../../engine/money.dart';
import '../format.dart';

/// جدول إطفاء القروض (بنكي + ميسّر) — أصل وفائدة وقسط ورصيد لكل شهر.
/// الحساب من `amortizationSchedule` نفسه الذي يغذّي المحرك — لا منطق جديد.
class LoanScheduleScreen extends StatelessWidget {
  final FinancialInputs inputs;
  final String projectName;

  const LoanScheduleScreen({
    super.key,
    required this.inputs,
    required this.projectName,
  });

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final f = inputs.financing;
    final bank = amortizationSchedule(
      principal: f.loanPrincipal,
      annualRate: f.effectiveBankRate,
      termMonths: f.termMonths,
      graceMonths: f.graceMonths,
      dayCount: f.dayCount,
    );
    final soft = amortizationSchedule(
      principal: f.softLoanPrincipal,
      annualRate: f.softLoanAnnualRate,
      termMonths: f.softLoanTermMonths,
      graceMonths: f.softLoanGraceMonths,
      dayCount: f.dayCount,
    );
    final months = bank.length > soft.length ? bank.length : soft.length;
    final hasGrace = bank.any((r) => r.capitalized) || soft.any((r) => r.capitalized);

    AmortizationRow? at(List<AmortizationRow> rows, int month) =>
        month <= rows.length ? rows[month - 1] : null;

    Decimal sumOf(List<AmortizationRow>? rows, Decimal Function(AmortizationRow) pick) =>
        (rows ?? const <AmortizationRow>[])
            .fold(Decimal.zero, (s, r) => s + pick(r));

    return Scaffold(
      appBar: AppBar(
        title: Text('جدول سداد القروض — $projectName',
            style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16)),
      ),
      body: months == 0
          ? const Center(child: Text('لا توجد قروض في هذا المشروع.'))
          : Scrollbar(
              child: SingleChildScrollView(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Padding(
                      padding: const EdgeInsets.fromLTRB(16, 14, 16, 0),
                      child: Wrap(
                        spacing: 16,
                        runSpacing: 4,
                        children: [
                          if (f.loanPrincipal > Decimal.zero)
                            Text(
                                'القرض البنكي: ${moneyText(f.loanPrincipal)} بـ ${percentText(f.effectiveBankRate.shift(2))} على ${f.termMonths} شهراً${f.graceMonths > 0 ? ' (إمهال ${f.graceMonths})' : ''}',
                                style: const TextStyle(fontSize: 12.5)),
                          if (f.softLoanPrincipal > Decimal.zero)
                            Text(
                                'القرض الميسّر: ${moneyText(f.softLoanPrincipal)} بـ ${percentText(f.softLoanAnnualRate.shift(2))} على ${f.softLoanTermMonths} شهراً${f.softLoanGraceMonths > 0 ? ' (إمهال ${f.softLoanGraceMonths})' : ''}',
                                style: const TextStyle(fontSize: 12.5)),
                        ],
                      ),
                    ),
                    SingleChildScrollView(
                      scrollDirection: Axis.horizontal,
                      child: DataTable(
                        headingRowColor:
                            WidgetStatePropertyAll(scheme.surfaceContainerHighest),
                        columnSpacing: 16,
                        horizontalMargin: 12,
                        columns: const [
                          DataColumn(label: Text('الشهر')),
                          DataColumn(label: Text('أصل بنكي'), numeric: true),
                          DataColumn(label: Text('فائدة بنكي'), numeric: true),
                          DataColumn(label: Text('قسط بنكي'), numeric: true),
                          DataColumn(label: Text('أصل ميسّر'), numeric: true),
                          DataColumn(label: Text('فائدة ميسّر'), numeric: true),
                          DataColumn(label: Text('قسط ميسّر'), numeric: true),
                          DataColumn(label: Text('مجموع القسط'), numeric: true),
                          DataColumn(label: Text('الرصيد المتبقي'), numeric: true),
                        ],
                        rows: [
                          for (var m = 1; m <= months; m++)
                            DataRow(cells: [
                              DataCell(Text('$m')),
                              DataCell(_num(at(bank, m)?.principal ?? Decimal.zero)),
                              DataCell(_num(at(bank, m)?.interest ?? Decimal.zero)),
                              DataCell(_num(at(bank, m)?.payment ?? Decimal.zero)),
                              DataCell(_num(at(soft, m)?.principal ?? Decimal.zero)),
                              DataCell(_num(at(soft, m)?.interest ?? Decimal.zero)),
                              DataCell(_num(at(soft, m)?.payment ?? Decimal.zero)),
                              DataCell(_num((at(bank, m)?.payment ?? Decimal.zero) +
                                  (at(soft, m)?.payment ?? Decimal.zero))),
                              DataCell(_num((at(bank, m)?.closing ?? Decimal.zero) +
                                  (at(soft, m)?.closing ?? Decimal.zero))),
                            ]),
                        ],
                      ),
                    ),
                    Padding(
                      padding: const EdgeInsets.fromLTRB(16, 10, 16, 24),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          if (bank.isNotEmpty)
                            Text(
                                'مجموع فوائد القرض البنكي: ${moneyText(sumOf(bank, (r) => r.interest))}',
                                style: const TextStyle(fontSize: 12.5)),
                          if (soft.isNotEmpty)
                            Text(
                                'مجموع فوائد القرض الميسّر: ${moneyText(sumOf(soft, (r) => r.interest))}',
                                style: const TextStyle(fontSize: 12.5)),
                          if (hasGrace)
                            const Padding(
                              padding: EdgeInsets.only(top: 6),
                              child: Text(
                                  'أشهر الإمهال: الفائدة تُرسمل على الأصل ولا تُدفع نقداً (الأقساط صفر).',
                                  style: TextStyle(fontSize: 12)),
                            ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
            ),
    );
  }

  Widget _num(Decimal value) => Text(
        fmtThousands(value, fractionDigits: 2),
        textDirection: TextDirection.ltr,
        style: const TextStyle(fontSize: 12),
      );
}
