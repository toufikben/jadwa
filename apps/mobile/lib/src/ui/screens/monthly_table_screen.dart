import 'package:decimal/decimal.dart';
import 'package:flutter/material.dart';

import '../../engine/calc.dart';
import '../../engine/money.dart';

class MonthlyTableScreen extends StatelessWidget {
  final FinancialOutputs outputs;
  final String projectName;

  const MonthlyTableScreen({
    super.key,
    required this.outputs,
    required this.projectName,
  });

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final rows = outputs.monthly;
    return Scaffold(
      appBar: AppBar(
        title: Text('التدفق الشهري — $projectName',
            style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16)),
      ),
      body: Scrollbar(
        child: SingleChildScrollView(
          scrollDirection: Axis.vertical,
          child: SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            child: DataTable(
              headingRowColor:
                  WidgetStatePropertyAll(scheme.surfaceContainerHighest),
              columnSpacing: 18,
              horizontalMargin: 12,
              columns: const [
                DataColumn(label: Text('الشهر')),
                DataColumn(label: Text('الوحدات'), numeric: true),
                DataColumn(label: Text('الإيراد'), numeric: true),
                DataColumn(label: Text('التكلفة'), numeric: true),
                DataColumn(label: Text('EBITDA'), numeric: true),
                DataColumn(label: Text('الضريبة'), numeric: true),
                DataColumn(label: Text('خدمة الدين'), numeric: true),
                DataColumn(label: Text('صافي النقد'), numeric: true),
                DataColumn(label: Text('النقد التراكمي'), numeric: true),
              ],
              rows: [
                for (final r in rows)
                  DataRow(cells: [
                    DataCell(Text('${r.month}')),
                    DataCell(_num(r.units, digits: 2)),
                    DataCell(_num(r.revenue)),
                    DataCell(_num(r.cogs)),
                    DataCell(_num(r.ebitda)),
                    DataCell(_num(r.tax)),
                    DataCell(_num(r.debtService)),
                    DataCell(_num(r.netCashFlow)),
                    DataCell(_num(r.cumulativeCash)),
                  ]),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _num(Decimal value, {int digits = 2}) {
    final text = fmtThousands(value, fractionDigits: digits);
    return Text(
      text,
      textDirection: TextDirection.ltr,
      style: const TextStyle(fontSize: 12),
    );
  }
}
