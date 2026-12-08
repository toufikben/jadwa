/// بناء «مستند المدخلات» الذي تُحسب منه بصمة SHA-256 المطابقة للمحرّك المرجعي.
///
/// السبب: المحرّك المرجعي (Python) يبصم مستند JSON للقيم كما كُتبت
/// (الكسور نصوص بنصّها الحرفي). التطبيق عند التحليل يفقِد «مقياس» العدد
/// (1687600.00 ⇒ 1687600)، فتختلف البصمة لنفس الأرقام — تعارض حقيقي.
///
/// الحل: نحتفظ بنصّ الحقل كما استُورد، ولا نستبدله إلا إذا عدّله المستخدم.
library;

import 'package:decimal/decimal.dart';

import 'format.dart';

/// [percent]: يُخزَّن في المستند ككسر نصّي ("0.0574") ويُعرَض كنسبة (5.74).
enum FieldKind { amount, integer, percent, text, flag }

class SourceField {
  /// مفتاح حقل الإدخال في الواجهة (TextEditingController) أو حالة داخلية.
  final String key;

  /// مسار الحقل في مستند JSON (مفاتيح نصية وفهارس قوائم).
  final List<Object> path;
  final FieldKind kind;

  const SourceField(this.key, this.path, this.kind);
}

/// كل حقول المدخلات — تطابق مفاتيح `FinancialInputs.toJson()` حرفياً.
final List<SourceField> kSourceFields = [
  // المشروع والأفق
  SourceField('horizon', ['horizon_months'], FieldKind.integer),
  SourceField('ramp', ['ramp_up_months'], FieldKind.integer),
  SourceField('discount', ['discount_rate_annual'], FieldKind.percent),
  SourceField('ownerDraw', ['owner_draw_month'], FieldKind.amount),
  // رأس المال
  SourceField('equipment', ['capex', 'equipment'], FieldKind.amount),
  SourceField('fitOut', ['capex', 'fit_out'], FieldKind.amount),
  SourceField('vehicles', ['capex', 'vehicles'], FieldKind.amount),
  SourceField('permits', ['capex', 'permits'], FieldKind.amount),
  SourceField('depositMonths', ['capex', 'deposit_months'], FieldKind.integer),
  SourceField('contingency', ['capex', 'contingency_pct'], FieldKind.percent),
  SourceField('eqLife', ['capex', 'equipment_life_years'], FieldKind.integer),
  SourceField('fitLife', ['capex', 'fit_out_life_years'], FieldKind.integer),
  SourceField('vehLife', ['capex', 'vehicles_life_years'], FieldKind.integer),
  // رأس المال العامل
  SourceField('initialStock', ['working_capital', 'initial_stock'], FieldKind.amount),
  SourceField('receivableDays', ['working_capital', 'receivable_days'], FieldKind.integer),
  SourceField('payableDays', ['working_capital', 'payable_days'], FieldKind.integer),
  SourceField('cashBuffer', ['working_capital', 'cash_buffer_months'], FieldKind.integer),
  // مصاريف ثابتة
  SourceField('rent', ['opex_fixed', 'rent_month'], FieldKind.amount),
  SourceField('salaries', ['opex_fixed', 'salaries_month'], FieldKind.amount),
  SourceField('utilities', ['opex_fixed', 'utilities_month'], FieldKind.amount),
  SourceField('insurance', ['opex_fixed', 'insurance_year'], FieldKind.amount),
  SourceField('admin', ['opex_fixed', 'admin_month'], FieldKind.amount),
  SourceField('other', ['opex_fixed', 'other_month'], FieldKind.amount),
  // مصاريف متغيرة
  SourceField('unitCost', ['opex_variable', 'unit_cost'], FieldKind.amount),
  SourceField('packaging', ['opex_variable', 'packaging_unit'], FieldKind.amount),
  SourceField('delivery', ['opex_variable', 'delivery_unit'], FieldKind.amount),
  SourceField('commission', ['opex_variable', 'commission_pct'], FieldKind.percent),
  // الإيراد
  SourceField('price', ['revenue', 'price_per_unit'], FieldKind.amount),
  SourceField('units', ['revenue', 'units_month_1'], FieldKind.amount),
  SourceField('growth', ['revenue', 'growth_pct_month'], FieldKind.percent),
  SourceField('maturity', ['revenue', 'maturity_month'], FieldKind.integer),
  SourceField('workingDays', ['revenue', 'working_days_month'], FieldKind.integer),
  SourceField('unitLabel', ['revenue', 'unit_label'], FieldKind.text),
  for (var i = 0; i < 12; i++)
    SourceField('season_$i', ['revenue', 'seasonality', i], FieldKind.amount),
  // التمويل
  SourceField('ownEquity', ['financing', 'own_equity'], FieldKind.amount),
  SourceField('loanPrincipal', ['financing', 'loan_principal'], FieldKind.amount),
  SourceField('loanRate', ['financing', 'annual_rate'], FieldKind.percent),
  SourceField('loanTerm', ['financing', 'term_months'], FieldKind.integer),
  SourceField('loanGrace', ['financing', 'grace_months'], FieldKind.integer),
  SourceField('softPrincipal', ['financing', 'soft_loan_principal'], FieldKind.amount),
  SourceField('softRate', ['financing', 'soft_loan_annual_rate'], FieldKind.percent),
  SourceField('softTerm', ['financing', 'soft_loan_term_months'], FieldKind.integer),
  SourceField('softGrace', ['financing', 'soft_loan_grace_months'], FieldKind.integer),
  SourceField('subsidy', ['financing', 'bank_rate_subsidy_pct'], FieldKind.percent),
  SourceField('dayCount', ['financing', 'day_count'], FieldKind.text),
  // الضرائب
  SourceField('regime', ['tax', 'regime'], FieldKind.text),
  SourceField('activityKind', ['tax', 'activity_kind'], FieldKind.text),
  SourceField('ifuEligible', ['tax', 'ifu_eligible'], FieldKind.flag),
  SourceField('ifuRate', ['tax', 'ifu_rate'], FieldKind.percent),
  SourceField('ifuCeiling', ['tax', 'ifu_ceiling'], FieldKind.amount),
  SourceField('ifuMinimum', ['tax', 'ifu_minimum_annual'], FieldKind.amount),
  SourceField('ibsRate', ['tax', 'ibs_rate'], FieldKind.percent),
  SourceField('ibsMinimum', ['tax', 'ibs_minimum_annual'], FieldKind.amount),
  SourceField('vatRate', ['tax', 'vat_rate'], FieldKind.percent),
  SourceField('vatRegistered', ['tax', 'vat_registered'], FieldKind.flag),
  SourceField('amountsAre', ['tax', 'amounts_are'], FieldKind.text),
  SourceField('cnas', ['tax', 'cnas_employer_pct'], FieldKind.percent),
  SourceField('casnos', ['tax', 'casnos_annual'], FieldKind.amount),
  SourceField('casnosInOpex', ['tax', 'casnos_in_opex'], FieldKind.flag),
  SourceField('exemptionMonths', ['tax', 'tax_exemption_months'], FieldKind.integer),
  SourceField('exemptionKeepsMinimum', ['tax', 'exemption_keeps_minimum'], FieldKind.flag),
];

Map<String, dynamic> deepCopyJson(Map<String, dynamic> src) {
  Map<String, dynamic> walk(Map m) => {
        for (final e in m.entries) e.key.toString(): _copyValue(e.value),
      };
  return walk(src);
}

dynamic _copyValue(dynamic v) {
  if (v is Map) return {for (final e in v.entries) e.key.toString(): _copyValue(e.value)};
  if (v is List) return [for (final e in v) _copyValue(e)];
  return v;
}

dynamic readPath(Map<String, dynamic> doc, List<Object> path) {
  dynamic cur = doc;
  for (final seg in path) {
    if (cur is Map) {
      cur = cur[seg];
    } else if (cur is List && seg is int) {
      if (seg < 0 || seg >= cur.length) return null;
      cur = cur[seg];
    } else {
      return null;
    }
    if (cur == null) return null;
  }
  return cur;
}

void writePath(Map<String, dynamic> doc, List<Object> path, dynamic value) {
  dynamic cur = doc;
  for (var i = 0; i < path.length - 1; i++) {
    final seg = path[i];
    if (cur is Map) {
      var next = cur[seg];
      if (next == null) {
        next = (path[i + 1] is int) ? <dynamic>[] : <String, dynamic>{};
        cur[seg] = next;
      }
      cur = next;
    } else if (cur is List && seg is int) {
      while (cur.length <= seg) {
        cur.add(null);
      }
      var next = cur[seg];
      if (next == null) {
        next = (path[i + 1] is int) ? <dynamic>[] : <String, dynamic>{};
        cur[seg] = next;
      }
      cur = next;
    } else {
      return;
    }
  }
  final last = path.last;
  if (cur is Map) {
    cur[last] = value;
  } else if (cur is List && last is int) {
    while (cur.length <= last) {
      cur.add(null);
    }
    cur[last] = value;
  }
}

/// النصّ الحرفي لحقل في مستند المصدر (إن وُجد) — لتهيئة حقول الواجهة.
String? literalAt(Map<String, dynamic> doc, List<Object> path) {
  final v = readPath(doc, path);
  if (v == null) return null;
  return v.toString();
}

/// تحويل نصّ كسر-عشري (كما في المستند) إلى نصّ نسبة مئوية للعرض (×100).
String fractionToPercentLiteral(String literal) {
  final d = Decimal.tryParse(literal.trim());
  if (d == null) return literal;
  return plainNum(d.shift(2));
}

/// تحويل نصّ النسبة المئوية كما تكتبها الواجهة إلى الكسر العشري للمستند (÷100).
String percentTextToFraction(String text) {
  final d = Decimal.tryParse(text.trim());
  if (d == null) return text.trim();
  return plainNum(d.shift(-2));
}

/// يبني مستند المدخلات النهائي:
///   - القيم غير المعدَّلة تبقى بنصّها الحرفي من [template]،
///   - والمعدَّلة تُستبدل: integer⇒int، amount⇒نص، text/flag⇒قيمة الحالة.
Map<String, dynamic> buildSourceInputs({
  required Map<String, dynamic> template,
  required Map<String, String> seeded,
  required Map<String, String> current,
  required Map<String, dynamic> states,
}) {
  final doc = deepCopyJson(template);
  for (final field in kSourceFields) {
    switch (field.kind) {
      case FieldKind.flag:
        final v = states[field.key];
        if (v != null) writePath(doc, field.path, v);
        break;
      case FieldKind.text:
        final v = states[field.key] ?? current[field.key];
        if (v != null) writePath(doc, field.path, v);
        break;
      case FieldKind.integer:
        final now = current[field.key];
        if (now == null) break;
        if (seeded[field.key] == now) break; // لم يُعدّل ⇒ أبقِ النصّ الأصلي
        final parsed = int.tryParse(now.trim());
        writePath(doc, field.path, parsed ?? 0);
        break;
      case FieldKind.amount:
        final now = current[field.key];
        if (now == null) break;
        if (seeded[field.key] == now) break;
        writePath(doc, field.path, now.trim());
        break;
      case FieldKind.percent:
        final now = current[field.key];
        if (now == null) break;
        if (seeded[field.key] == now) break; // لم يُعدّل ⇒ أبقِ الكسر الحرفي
        // المستند يخزن النسب كسورًا والأرقام في الواجهة نسبًا (×100).
        writePath(doc, field.path, percentTextToFraction(now));
        break;
    }
  }
  return doc;
}
