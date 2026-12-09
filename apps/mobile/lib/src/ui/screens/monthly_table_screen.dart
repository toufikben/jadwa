import 'dart:math' as math;

import 'package:decimal/decimal.dart';
import 'package:flutter/material.dart';

import '../../engine/calc.dart';
import '../../engine/money.dart';
import '../format.dart';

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
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 14, 16, 4),
                child: _CashChartCard(outputs: outputs),
              ),
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 10, 16, 4),
                child: _AnnualSummary(outputs: outputs),
              ),
              SingleChildScrollView(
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
            ],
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

/// ملخص سنوي مدمج فوق الجدول الشهري — تجميع متواضع لكتل 12 شهراً
/// من صفوف المحرك نفسها (لا حساب جديد).
class _AnnualSummary extends StatelessWidget {
  final FinancialOutputs outputs;

  const _AnnualSummary({required this.outputs});

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final years = <int, ({Decimal rev, Decimal ebitda, Decimal tax, Decimal net})>{};
    for (final r in outputs.monthly) {
      final y = (r.month - 1) ~/ 12;
      final cur = years[y] ??
          (rev: Decimal.zero, ebitda: Decimal.zero, tax: Decimal.zero, net: Decimal.zero);
      years[y] = (
        rev: cur.rev + r.revenue,
        ebitda: cur.ebitda + r.ebitda,
        tax: cur.tax + r.tax,
        net: cur.net + r.netCashFlow,
      );
    }
    if (years.isEmpty) return const SizedBox.shrink();
    Widget num(Decimal v) => Text(fmtThousands(v, fractionDigits: 2),
        textDirection: TextDirection.ltr,
        style: const TextStyle(fontSize: 12));

    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: scheme.surfaceContainerHighest.withValues(alpha: 0.45),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: scheme.outlineVariant.withValues(alpha: 0.6)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text('ملخص سنوي',
              style: TextStyle(
                  fontSize: 13,
                  fontWeight: FontWeight.w700,
                  color: scheme.onSurfaceVariant)),
          const SizedBox(height: 8),
          SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            child: DataTable(
              headingRowColor:
                  WidgetStatePropertyAll(scheme.surfaceContainerHighest),
              columnSpacing: 16,
              horizontalMargin: 8,
              columns: const [
                DataColumn(label: Text('السنة')),
                DataColumn(label: Text('الإيراد'), numeric: true),
                DataColumn(label: Text('EBITDA'), numeric: true),
                DataColumn(label: Text('الضريبة'), numeric: true),
                DataColumn(label: Text('صافي النقد'), numeric: true),
              ],
              rows: [
                for (final e in years.entries)
                  DataRow(cells: [
                    DataCell(Text('السنة ${e.key + 1}')),
                    DataCell(num(e.value.rev)),
                    DataCell(num(e.value.ebitda)),
                    DataCell(num(e.value.tax)),
                    DataCell(num(e.value.net)),
                  ]),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// بطاقة مخطط النقد التراكمي — خط واحد وخط صفر مرجعي، بلا حزم رسوم.
class _CashChartCard extends StatelessWidget {
  final FinancialOutputs outputs;

  const _CashChartCard({required this.outputs});

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final rows = outputs.monthly;
    if (rows.isEmpty) return const SizedBox.shrink();
    var lo = 0.0;
    var hi = 0.0;
    for (final r in rows) {
      final v = r.cumulativeCash.toDouble();
      lo = math.min(lo, v);
      hi = math.max(hi, v);
    }
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: scheme.surfaceContainerHighest.withValues(alpha: 0.45),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: scheme.outlineVariant.withValues(alpha: 0.6)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text('النقد التراكمي عبر الأفق (دج)',
              style: TextStyle(
                  fontSize: 13,
                  fontWeight: FontWeight.w700,
                  color: scheme.onSurfaceVariant)),
          const SizedBox(height: 8),
          SizedBox(
            height: 170,
            child: LayoutBuilder(
              builder: (context, constraints) => CustomPaint(
                key: const Key('cashChart'),
                size: Size(constraints.maxWidth, 170),
                painter: _CashPainter(
                  values: [for (final r in rows) r.cumulativeCash.toDouble()],
                  color: scheme.primary,
                  zeroColor: scheme.onSurfaceVariant,
                ),
              ),
            ),
          ),
          const SizedBox(height: 6),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text('الأدنى: ${moneyText(Decimal.parse(lo.toStringAsFixed(2)))}',
                  style: const TextStyle(fontSize: 11)),
              Text('الأعلى: ${moneyText(Decimal.parse(hi.toStringAsFixed(2)))}',
                  style: const TextStyle(fontSize: 11)),
            ],
          ),
        ],
      ),
    );
  }
}

class _CashPainter extends CustomPainter {
  final List<double> values;
  final Color color;
  final Color zeroColor;

  const _CashPainter({
    required this.values,
    required this.color,
    required this.zeroColor,
  });

  @override
  void paint(Canvas canvas, Size size) {
    if (values.length < 2) return;
    var lo = 0.0;
    var hi = 0.0;
    for (final v in values) {
      lo = math.min(lo, v);
      hi = math.max(hi, v);
    }
    final span = (hi - lo) == 0 ? 1.0 : (hi - lo);
    final pad = span * 0.06;
    lo -= pad;
    hi += pad;
    double yOf(double v) => size.height - (v - lo) / (hi - lo) * size.height;
    // RTL: الشهر 1 عند اليمين.
    double xOf(int i) =>
        size.width - size.width * i / (values.length - 1);

    final zeroY = yOf(0);
    final zeroPaint = Paint()
      ..color = zeroColor.withValues(alpha: 0.55)
      ..strokeWidth = 1;
    canvas.drawLine(Offset(0, zeroY), Offset(size.width, zeroY), zeroPaint);

    final line = Path();
    for (var i = 0; i < values.length; i++) {
      final p = Offset(xOf(i), yOf(values[i]));
      if (i == 0) {
        line.moveTo(p.dx, p.dy);
      } else {
        line.lineTo(p.dx, p.dy);
      }
    }
    final fill = Path.from(line)
      ..lineTo(xOf(values.length - 1), zeroY)
      ..lineTo(xOf(0), zeroY)
      ..close();
    canvas.drawPath(
        fill, Paint()..color = color.withValues(alpha: 0.10));
    canvas.drawPath(
      line,
      Paint()
        ..color = color
        ..strokeWidth = 2
        ..style = PaintingStyle.stroke
        ..strokeJoin = StrokeJoin.round,
    );
  }

  @override
  bool shouldRepaint(_CashPainter old) =>
      old.values != values || old.color != color || old.zeroColor != zeroColor;
}
