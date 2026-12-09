import 'package:decimal/decimal.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart' show Clipboard, ClipboardData;

import '../../engine/calc.dart';
import '../../engine/models.dart';
import '../format.dart';
import '../whatif.dart';
import '../widgets.dart';
import 'loan_schedule_screen.dart';
import 'methodology_screen.dart';
import 'monthly_table_screen.dart';

class ResultsScreen extends StatelessWidget {
  final FinancialInputs inputs;
  final FinancialOutputs outputs;
  final String projectName;

  /// بصمة مستند المدخلات الأصلية — تطابق `inputs_hash` للمحرّك المرجعي.
  final String inputsHash;

  /// تحليل «ماذا لو» محسوب في طبقة الإدخال (اختياري للتوافق مع الاختبارات).
  final List<ScenarioView>? scenarios;
  final List<SensitivityView>? sensitivity;

  const ResultsScreen({
    super.key,
    required this.inputs,
    required this.outputs,
    required this.projectName,
    required this.inputsHash,
    this.scenarios,
    this.sensitivity,
  });

  Color _npvColor(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return outputs.npv.compareTo(Decimal.zero) >= 0
        ? const Color(0xFF0E7C6B)
        : scheme.error;
  }

  String _verdictLabel(String? verdict) {
    switch (verdict) {
      case 'already_below_bep':
        return 'تحت التعادل أصلاً';
      case 'very_fragile':
        return 'هشّ جداً';
      case 'fragile':
        return 'هشّ';
      case 'moderate':
        return 'متوسّط';
      case 'robust':
        return 'متين';
      default:
        return 'بيانات غير كافية';
    }
  }

  String _scenarioLabel(String key) {
    switch (key) {
      case 'policy':
        return 'معدّل التوجيه';
      case 'reference':
        return 'الفائدة المرجعية';
      case 'leasing':
        return 'الإيجار التمويلي';
      default:
        return key;
    }
  }

  Color _severityColor(BuildContext context, String severity) {
    final scheme = Theme.of(context).colorScheme;
    switch (severity) {
      case 'critical':
        return scheme.error;
      case 'caution':
        return const Color(0xFFB26A00);
      default:
        return const Color(0xFF2563EB);
    }
  }

  IconData _severityIcon(String severity) {
    switch (severity) {
      case 'critical':
        return Icons.error_outline;
      case 'caution':
        return Icons.warning_amber_outlined;
      default:
        return Icons.info_outline;
    }
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final shortHash = inputsHash.length >= 12
        ? inputsHash.substring(0, 12)
        : inputsHash;

    return Scaffold(
      appBar: AppBar(
        title: Text('نتائج — $projectName',
            style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 17)),
        actions: [
          IconButton(
            tooltip: 'المنهجية',
            onPressed: () => Navigator.of(context).push(
                MaterialPageRoute(builder: (_) => const MethodologyScreen())),
            icon: const Icon(Icons.menu_book_outlined),
          ),
        ],
      ),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(16, 8, 16, 28),
        children: [
          LayoutBuilder(builder: (context, constraints) {
            final w = (constraints.maxWidth - 10) / 2;
            return Wrap(
              spacing: 10,
              runSpacing: 10,
              children: [
                SizedBox(
                  width: w,
                  child: KpiCard(
                    label: 'صافي القيمة الحالية (NPV)',
                    value: moneyText(outputs.npv),
                    note:
                        'قبل خدمة الدين، بخصم ${percentText(outputs.discountRateAnnual.shift(2))}',
                    accent: _npvColor(context),
                  ),
                ),
                SizedBox(
                  width: w,
                  child: KpiCard(
                    label: 'معدّل العائد الداخلي (IRR)',
                    value: outputs.irr == null
                        ? '—'
                        : percentText(outputs.irr!.shift(2)),
                    note: outputs.irrNote ??
                        (outputs.irr == null ? 'لا يتقارب' : 'سنوي'),
                  ),
                ),
                SizedBox(
                  width: w,
                  child: KpiCard(
                    label: 'فترة الاسترداد',
                    value: outputs.paybackMonth == null
                        ? 'لا تعود داخل الأفق'
                        : '${outputs.paybackMonth} شهراً',
                    note: 'على أموال المالك بعد خدمة الدين',
                    accent: outputs.paybackMonth == null
                        ? scheme.error
                        : const Color(0xFF0E7C6B),
                  ),
                ),
                SizedBox(
                  width: w,
                  child: KpiCard(
                    label: 'مدى التمويل (Runway)',
                    value: outputs.firstCashNegativeMonth == null
                        ? 'لا يوجد عجز نقدي'
                        : '${numberText(outputs.runwayMonths)} شهراً',
                    note: outputs.firstCashNegativeMonth == null
                        ? 'النقد التراكمي لا يهبط تحت الصفر في الأفق'
                        : 'أول شهر نقد سالب: ${outputs.firstCashNegativeMonth}',
                    accent: outputs.firstCashNegativeMonth == null
                        ? const Color(0xFF0E7C6B)
                        : const Color(0xFFB26A00),
                  ),
                ),
                SizedBox(
                  width: w,
                  child: KpiCard(
                    label: 'نقطة التعادل',
                    value: '${numberText(outputs.bepUnitsMonth)} وحدة/شهر',
                    note: '≈ ${moneyText(outputs.bepValueMonth)} إيراداً',
                  ),
                ),
                SizedBox(
                  width: w,
                  child: KpiCard(
                    label: 'هامش الأمان',
                    value: outputs.stress?.tolerancePct == null
                        ? '—'
                        : percentText(outputs.stress!.tolerancePct!),
                    note: outputs.stress == null
                        ? null
                        : _verdictLabel(outputs.stress!.verdict),
                    accent: (outputs.stress?.tolerancePct?.compareTo(
                                Decimal.fromInt(10)) ??
                            -1) <
                            0
                        ? scheme.error
                        : const Color(0xFF0E7C6B),
                  ),
                ),
                SizedBox(
                  width: w,
                  child: KpiCard(
                    label: 'أدنى تغطية خدمة الدين (DSCR)',
                    value: outputs.dscrMin == null
                        ? '—'
                        : numberText(outputs.dscrMin!),
                    note: outputs.dscrMin == null
                        ? 'لا توجد أقساط دين'
                        : 'تحت 1 يعني EBITDA لا يغطي القسط',
                  ),
                ),
                SizedBox(
                  width: w,
                  child: KpiCard(
                    label: 'هامش الربح الإجمالي',
                    value: percentText(outputs.grossMarginPct),
                    note: 'بعد تكلفة البضاعة والعمولة',
                  ),
                ),
              ],
            );
          }),
          const SizedBox(height: 18),
          Text('التمويل والسيولة',
              style: TextStyle(
                  fontSize: 14,
                  fontWeight: FontWeight.w700,
                  color: scheme.onSurfaceVariant)),
          const SizedBox(height: 8),
          _line(context, 'رأس المال الابتدائي المطلوب', moneyText(outputs.initialCapex)),
          _line(context, 'منه رأس مال عامل', moneyText(outputs.workingCapitalNeed)),
          _line(context, 'ذروة فجوة التمويل', moneyText(outputs.peakFundingGap)),
          _line(
            context,
            'أول شهر نقد سالب',
            outputs.firstCashNegativeMonth == null
                ? 'لا يوجد'
                : 'الشهر ${outputs.firstCashNegativeMonth}',
          ),
          if (outputs.ifuExitYear != null)
            _line(context, 'الخروج من IFU إلى IBS',
                'من السنة ${outputs.ifuExitYear} (لا رجوع)'),
          const SizedBox(height: 18),
          Text('NPV بثلاثة معدّلات خصم',
              style: TextStyle(
                  fontSize: 14,
                  fontWeight: FontWeight.w700,
                  color: scheme.onSurfaceVariant)),
          const SizedBox(height: 8),
          for (final row in outputs.npvByRate)
            _line(
              context,
              '${_scenarioLabel(row.key)} (${percentText(row.rate.shift(2))})',
              moneyText(row.npv),
              small: true,
            ),
          if (scenarios != null && scenarios!.isNotEmpty) ...[
            const SizedBox(height: 18),
            Text('السيناريوهات — ماذا لو تغيّرت الفرضيات؟',
                style: TextStyle(
                    fontSize: 14,
                    fontWeight: FontWeight.w700,
                    color: scheme.onSurfaceVariant)),
            const SizedBox(height: 8),
            for (final sc in scenarios!) ...[
              _line(context, '${sc.labelAr} — ${_shiftText(sc)}',
                  moneyText(sc.npv),
                  small: true),
              Padding(
                padding: const EdgeInsets.only(bottom: 6),
                child: Text(_scenarioNote(sc),
                    style: TextStyle(
                        fontSize: 11.5, color: scheme.onSurfaceVariant)),
              ),
            ],
          ],
          if (sensitivity != null && sensitivity!.isNotEmpty) ...[
            const SizedBox(height: 18),
            Text(
                'تحليل الحساسية — أثر ±${percentText(sensitivity!.first.deltaPct.shift(2))} على NPV',
                style: TextStyle(
                    fontSize: 14,
                    fontWeight: FontWeight.w700,
                    color: scheme.onSurfaceVariant)),
            const SizedBox(height: 8),
            for (final sr in sensitivity!) ...[
              _line(context, sr.labelAr,
                  '${moneyText(sr.impact)} (${percentText(sr.swingPct)})',
                  small: true),
              Padding(
                padding: const EdgeInsets.only(bottom: 6),
                child: Text(
                    'NPV عند −${percentText(sr.deltaPct.shift(2))}: ${moneyText(sr.npvLow)}'
                    '  •  عند +${percentText(sr.deltaPct.shift(2))}: ${moneyText(sr.npvHigh)}',
                    style: TextStyle(
                        fontSize: 11.5, color: scheme.onSurfaceVariant)),
              ),
            ],
          ],
          if (outputs.warnings.isNotEmpty) ...[
            const SizedBox(height: 18),
            Text('تحذيرات النموذج',
                style: TextStyle(
                    fontSize: 14,
                    fontWeight: FontWeight.w700,
                    color: scheme.onSurfaceVariant)),
            const SizedBox(height: 8),
            for (final w in outputs.warnings)
              _warningCard(context, w, _severityColor(context, w.severity),
                  _severityIcon(w.severity)),
          ],
          const SizedBox(height: 18),
          OutlinedButton.icon(
            onPressed: () => Navigator.of(context).push(MaterialPageRoute(
              builder: (_) => MonthlyTableScreen(
                outputs: outputs,
                projectName: projectName,
              ),
            )),
            icon: const Icon(Icons.table_chart_outlined),
            label: const Text('عرض كل الأشهر'),
            style: OutlinedButton.styleFrom(
              minimumSize: const Size.fromHeight(48),
            ),
          ),
          if (inputs.financing.loanPrincipal > Decimal.zero ||
              inputs.financing.softLoanPrincipal > Decimal.zero) ...[
            const SizedBox(height: 10),
            OutlinedButton.icon(
              onPressed: () => Navigator.of(context).push(MaterialPageRoute(
                builder: (_) => LoanScheduleScreen(
                  inputs: inputs,
                  projectName: projectName,
                ),
              )),
              icon: const Icon(Icons.account_balance_outlined),
              label: const Text('جدول سداد القروض'),
              style: OutlinedButton.styleFrom(
                minimumSize: const Size.fromHeight(48),
              ),
            ),
          ],
          const SizedBox(height: 10),
          OutlinedButton.icon(
            onPressed: () => _copySummary(context),
            icon: const Icon(Icons.copy_all_outlined),
            label: const Text('نسخ ملخص النتائج (نص)'),
            style: OutlinedButton.styleFrom(
              minimumSize: const Size.fromHeight(48),
            ),
          ),
          const SizedBox(height: 14),
          Text(
            'بصمة المدخلات: $shortHash…  •  المحرّك ${outputs.engineVersion}',
            style: TextStyle(fontSize: 11, color: scheme.onSurfaceVariant),
          ),
          const SizedBox(height: 6),
          Text(
            'هذه النتائج حساب حتمي لمدخلاتك، وليست نصيحة مالية أو ضريبية. '
            'راجع أرقامك مع محاسب قبل أي قرار.',
            style: TextStyle(
                fontSize: 11.5, height: 1.5, color: scheme.onSurfaceVariant),
          ),
        ],
      ),
    );
  }

  String _shiftText(ScenarioView sc) {
    final parts = <String>[];
    void add(String label, Decimal v) {
      if (v != Decimal.zero) parts.add('$label ${percentText(v.shift(2))}');
    }

    add('طلب', sc.demandShift);
    add('سعر', sc.priceShift);
    add('تكلفة', sc.costShift);
    return parts.isEmpty ? 'بدون إزاحة' : parts.join(' • ');
  }

  String _scenarioNote(ScenarioView sc) {
    final parts = <String>[];
    parts.add(sc.paybackMonth == null
        ? 'لا استرداد داخل الأفق'
        : 'استرداد في الشهر ${sc.paybackMonth}');
    parts.add(sc.firstCashNegativeMonth == null
        ? 'لا عجز نقدي'
        : 'أول عجز نقدي في الشهر ${sc.firstCashNegativeMonth}');
    parts.add(sc.dscrMin == null
        ? 'لا خدمة دين'
        : 'أدنى DSCR = ${numberText(sc.dscrMin!)}');
    return parts.join(' • ');
  }

  /// ملخص نصي عربي كامل — يُنسخ كما هو إلى الحافظة (بلا شبكة، بلا أذونات).
  String _summaryText() {
    final o = outputs;
    final lines = <String>[
      'جدوى — ملخص تقدير المشروع',
      'المشروع: $projectName',
      'بصمة المدخلات: $inputsHash',
      'المحرك: ${o.engineVersion} • العملة: ${o.currency} • الأفق: ${o.horizonMonths} شهراً',
      '—',
      'صافي القيمة الحالية (NPV): ${moneyText(o.npv)} (خصم ${percentText(o.discountRateAnnual.shift(2))})',
      'معدل العائد الداخلي (IRR): ${o.irr == null ? (o.irrNote ?? 'لا يتقارب') : percentText(o.irr!.shift(2))}',
      'فترة الاسترداد: ${o.paybackMonth == null ? 'لا تعود داخل الأفق' : '${o.paybackMonth} شهراً'}',
      'نقطة التعادل: ${numberText(o.bepUnitsMonth)} وحدة/شهر (≈ ${moneyText(o.bepValueMonth)})',
      'هامش الأمان: ${o.stress?.tolerancePct == null ? '—' : percentText(o.stress!.tolerancePct!)} (${_verdictLabel(o.stress?.verdict)})',
      'هامش الربح الإجمالي: ${percentText(o.grossMarginPct)}',
      'أدنى تغطية خدمة الدين (DSCR): ${o.dscrMin == null ? 'لا توجد أقساط دين' : numberText(o.dscrMin!)}',
      'مدى التمويل (Runway): ${o.firstCashNegativeMonth == null ? 'لا يوجد عجز نقدي' : '${numberText(o.runwayMonths)} شهراً (أول شهر سالب: ${o.firstCashNegativeMonth})'}',
      '—',
      'رأس المال الابتدائي المطلوب: ${moneyText(o.initialCapex)} (منه رأس مال عامل ${moneyText(o.workingCapitalNeed)})',
      'ذروة فجوة التمويل: ${moneyText(o.peakFundingGap)}',
      if (o.ifuExitYear != null) 'الخروج من IFU إلى IBS: من السنة ${o.ifuExitYear}',
      '—',
      'NPV بثلاثة معدلات خصم:',
      for (final row in o.npvByRate)
        '  ${_scenarioLabel(row.key)} (${percentText(row.rate.shift(2))}): ${moneyText(row.npv)}',
    ];
    if (scenarios != null && scenarios!.isNotEmpty) {
      lines.add('—');
      lines.add('السيناريوهات:');
      for (final sc in scenarios!) {
        lines.add(
            '  ${sc.labelAr}: NPV = ${moneyText(sc.npv)} — ${_scenarioNote(sc)}');
      }
    }
    if (sensitivity != null && sensitivity!.isNotEmpty) {
      lines.add('—');
      lines.add(
          'تحليل الحساسية (أثر ±${percentText(sensitivity!.first.deltaPct.shift(2))} على NPV):');
      for (final sr in sensitivity!) {
        lines.add(
            '  ${sr.labelAr}: الأثر ${moneyText(sr.impact)} (${percentText(sr.swingPct)}) — NPV من ${moneyText(sr.npvLow)} إلى ${moneyText(sr.npvHigh)}');
      }
    }
    if (o.warnings.isNotEmpty) {
      lines.add('—');
      lines.add('تحذيرات النموذج:');
      for (final w in o.warnings) {
        lines.add('  [${w.code}] ${w.messageAr}');
      }
    }
    lines.add('—');
    lines.add(
        'هذه النتائج حساب حتمي لمدخلاتك، وليست نصيحة مالية أو ضريبية. راجع أرقامك مع محاسب قبل أي قرار.');
    return lines.join('\n');
  }

  Future<void> _copySummary(BuildContext context) async {
    final messenger = ScaffoldMessenger.of(context);
    try {
      await Clipboard.setData(ClipboardData(text: _summaryText()));
      messenger.showSnackBar(const SnackBar(
          content: Text('نُسخ الملخص إلى الحافظة — يمكنك لصقه في أي مكان.')));
    } catch (_) {
      messenger.showSnackBar(
          const SnackBar(content: Text('فشل النسخ على هذا الجهاز.')));
    }
  }

  Widget _line(BuildContext context, String label, String value,
      {bool small = false}) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 5),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Expanded(
            child: Text(label,
                style: TextStyle(
                    fontSize: small ? 12.5 : 13.5,
                    color: Theme.of(context).colorScheme.onSurfaceVariant)),
          ),
          const SizedBox(width: 10),
          Text(value,
              style: TextStyle(
                fontSize: small ? 12.5 : 13.5,
                fontWeight: FontWeight.w700,
              )),
        ],
      ),
    );
  }

  Widget _warningCard(BuildContext context, EngineWarning warning,
      Color color, IconData icon) {
    final scheme = Theme.of(context).colorScheme;
    return Container(
      margin: const EdgeInsets.only(bottom: 8),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.07),
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: color.withValues(alpha: 0.25)),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, size: 18, color: color),
          const SizedBox(width: 8),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(warning.messageAr,
                    style: TextStyle(
                        fontSize: 12.5,
                        height: 1.55,
                        color: scheme.onSurface)),
                const SizedBox(height: 4),
                Text('${warning.code}${warning.field == null ? '' : ' • ${warning.field}'}',
                    textDirection: TextDirection.ltr,
                    style: TextStyle(
                        fontSize: 10,
                        color: scheme.onSurfaceVariant,
                        fontFeatures: const [])),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
