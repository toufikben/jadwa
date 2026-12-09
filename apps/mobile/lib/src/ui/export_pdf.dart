/// تصدير PDF عبر لقطة بطاقة ملخص مرسومة بمحرّك Flutter نفسه.
///
/// لماذا صورة لا نص PDF مباشر؟ حزم PDF لا تُشكّل العربية (ربط الحروف)
/// بلا خطوط TTF وإعادة تشكيل — اللقطة تضمن عربية صحيحة مطابقة لما يراه
/// المستخدم على الشاشة، بحجم ملف صغير وبحد أدنى من التبعيات.
library;

import 'dart:ui' as ui;

import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart' show RenderRepaintBoundary;
import 'package:pdf/pdf.dart';
import 'package:pdf/widgets.dart' as pw;
import 'package:printing/printing.dart' show Printing;

import '../engine/calc.dart';
import 'format.dart';
import 'theme.dart';
import 'whatif.dart';

Future<void> showExportDialog(
  BuildContext context, {
  required FinancialOutputs outputs,
  required String projectName,
  required String inputsHash,
  List<ScenarioView>? scenarios,
  List<SensitivityView>? sensitivity,
  VoidCallback? onShared,
}) {
  return showDialog<void>(
    context: context,
    builder: (ctx) => _ExportDialog(
      outputs: outputs,
      projectName: projectName,
      inputsHash: inputsHash,
      scenarios: scenarios,
      sensitivity: sensitivity,
      onShared: onShared,
    ),
  );
}

class _ExportDialog extends StatefulWidget {
  final FinancialOutputs outputs;
  final String projectName;
  final String inputsHash;
  final List<ScenarioView>? scenarios;
  final List<SensitivityView>? sensitivity;
  final VoidCallback? onShared;

  const _ExportDialog({
    required this.outputs,
    required this.projectName,
    required this.inputsHash,
    this.scenarios,
    this.sensitivity,
    this.onShared,
  });

  @override
  State<_ExportDialog> createState() => _ExportDialogState();
}

class _ExportDialogState extends State<_ExportDialog> {
  final GlobalKey _boundaryKey = GlobalKey();
  bool _busy = false;

  Future<void> _sharePdf() async {
    setState(() => _busy = true);
    var ok = false;
    try {
      final boundary = _boundaryKey.currentContext!.findRenderObject()
          as RenderRepaintBoundary;
      final image = await boundary.toImage(pixelRatio: 3.0);
      final data = await image.toByteData(format: ui.ImageByteFormat.png);
      if (data != null) {
        final doc = pw.Document(title: 'Jadwa — ${widget.projectName}');
        doc.addPage(pw.Page(
          pageFormat: PdfPageFormat.a4,
          build: (_) => pw.Image(
            pw.MemoryImage(data.buffer.asUint8List()),
            fit: pw.BoxFit.contain,
          ),
        ));
        final bytes = await doc.save();
        ok = await Printing.sharePdf(
            bytes: bytes, filename: 'jadwa-summary.pdf');
      }
    } catch (_) {
      ok = false;
    }
    if (!mounted) return;
    setState(() => _busy = false);
    if (ok) widget.onShared?.call();
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(
        content: Text(ok
            ? 'أُنشئ ملف PDF بنجاح.'
            : 'تعذّر إنشاء PDF أو مشاركته على هذا الجهاز.')));
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('تصدير ملخص PDF'),
      content: SizedBox(
        width: 420,
        height: 540,
        child: FittedBox(
          fit: BoxFit.contain,
          child: RepaintBoundary(
            key: _boundaryKey,
            child: _PdfSummaryCard(
              outputs: widget.outputs,
              projectName: widget.projectName,
              inputsHash: widget.inputsHash,
              scenarios: widget.scenarios,
              sensitivity: widget.sensitivity,
            ),
          ),
        ),
      ),
      actions: [
        TextButton(
          onPressed: _busy ? null : () => Navigator.of(context).pop(),
          child: const Text('إغلاق'),
        ),
        FilledButton(
          onPressed: _busy ? null : _sharePdf,
          child: Text(_busy ? 'جارٍ الإنشاء...' : 'طباعة / مشاركة PDF'),
        ),
      ],
    );
  }
}

/// بطاقة الملخص القابلة للالتقاط — مرآة مصغرة لشاشة النتائج.
class _PdfSummaryCard extends StatelessWidget {
  final FinancialOutputs outputs;
  final String projectName;
  final String inputsHash;
  final List<ScenarioView>? scenarios;
  final List<SensitivityView>? sensitivity;

  const _PdfSummaryCard({
    required this.outputs,
    required this.projectName,
    required this.inputsHash,
    this.scenarios,
    this.sensitivity,
  });

  Widget _row(String label, String value) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 3),
        child: Row(
          children: [
            Expanded(
                child: Text(label, style: const TextStyle(fontSize: 12.5))),
            Text(value,
                style:
                    const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700)),
          ],
        ),
      );

  Widget _heading(String text) => Padding(
        padding: const EdgeInsets.only(top: 14, bottom: 4),
        child: Text(text,
            style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w800)),
      );

  @override
  Widget build(BuildContext context) {
    final o = outputs;
    final verdict = verdictFor(o);
    final scheme = Theme.of(context).colorScheme;
    return Container(
      width: 400,
      padding: const EdgeInsets.all(20),
      color: Colors.white,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text('جدوى — ملخص تقدير المشروع',
              style: TextStyle(
                  fontSize: 20,
                  fontWeight: FontWeight.w800,
                  color: kJadwaSeed)),
          const SizedBox(height: 4),
          Text(projectName,
              style:
                  const TextStyle(fontSize: 15, fontWeight: FontWeight.w700)),
          const SizedBox(height: 2),
          Text('بصمة المدخلات: $inputsHash',
              textDirection: TextDirection.ltr,
              style: TextStyle(fontSize: 10.5, color: scheme.onSurfaceVariant)),
          Text(
              'المحرك ${o.engineVersion} • الأفق ${o.horizonMonths} شهراً • الخصم ${percentText(o.discountRateAnnual.shift(2))}',
              style: TextStyle(fontSize: 11, color: scheme.onSurfaceVariant)),
          _heading('الحكم: ${verdict.label}'),
          _row('صافي القيمة الحالية (NPV)', moneyText(o.npv)),
          _row('معدل العائد الداخلي (IRR)',
              o.irr == null ? (o.irrNote ?? 'لا يتقارب') : percentText(o.irr!.shift(2))),
          _row('فترة الاسترداد',
              o.paybackMonth == null ? 'لا تعود داخل الأفق' : '${o.paybackMonth} شهراً'),
          _row('نقطة التعادل',
              '${numberText(o.bepUnitsMonth)} وحدة/شهر (≈ ${moneyText(o.bepValueMonth)})'),
          _row('هامش الأمان',
              o.stress?.tolerancePct == null ? '—' : percentText(o.stress!.tolerancePct!)),
          _row('هامش الربح الإجمالي', percentText(o.grossMarginPct)),
          _row('أدنى DSCR', o.dscrMin == null ? 'لا توجد أقساط دين' : numberText(o.dscrMin!)),
          _row('مدى التمويل',
              o.firstCashNegativeMonth == null ? 'لا عجز نقدي' : 'أول شهر سالب ${o.firstCashNegativeMonth}'),
          _heading('التمويل والسيولة'),
          _row('رأس المال الابتدائي المطلوب', moneyText(o.initialCapex)),
          _row('منه رأس مال عامل', moneyText(o.workingCapitalNeed)),
          _row('ذروة فجوة التمويل', moneyText(o.peakFundingGap)),
          if (o.ifuExitYear != null)
            _row('الخروج من IFU إلى IBS', 'من السنة ${o.ifuExitYear}'),
          _heading('NPV بثلاثة معدلات خصم'),
          for (final r in o.npvByRate)
            _row('${r.key} (${percentText(r.rate.shift(2))})', moneyText(r.npv)),
          if (scenarios != null && scenarios!.isNotEmpty) ...[
            _heading('السيناريوهات'),
            for (final sc in scenarios!)
              _row(sc.labelAr, moneyText(sc.npv)),
          ],
          if (sensitivity != null && sensitivity!.isNotEmpty) ...[
            _heading('الحساسية ±${percentText(sensitivity!.first.deltaPct.shift(2))} (الأعلى أثراً)'),
            for (final sr in sensitivity!.take(4))
              _row(sr.labelAr, moneyText(sr.impact)),
          ],
          if (o.warnings.isNotEmpty) ...[
            _heading('تحذيرات النموذج (${o.warnings.length})'),
            for (final w in o.warnings.take(8))
              Text('[${w.code}] ${w.messageAr}',
                  style: const TextStyle(fontSize: 11, height: 1.5)),
          ],
          const SizedBox(height: 14),
          Text(
              'هذه النتائج حساب حتمي لمدخلاتك، وليست نصيحة مالية أو ضريبية. راجع أرقامك مع محاسب قبل أي قرار.',
              style: TextStyle(
                  fontSize: 10.5,
                  height: 1.5,
                  color: scheme.onSurfaceVariant)),
        ],
      ),
    );
  }
}
