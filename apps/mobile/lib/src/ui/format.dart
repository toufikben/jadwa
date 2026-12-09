import 'package:decimal/decimal.dart';

import '../engine/money.dart';

/// تنسيق رقم عادي بلا فواصل آلاف (لحقول الإدخال).
String plainNum(Decimal v) {
  var s = v.toString();
  if (s.contains('.')) {
    s = s.replaceFirst(RegExp(r'0+$'), '');
    if (s.endsWith('.')) s = s.substring(0, s.length - 1);
  }
  return s;
}

String moneyText(Decimal v) => '${fmtThousands(v, fractionDigits: 2)} دج';

String numberText(Decimal v) => fmtThousands(v, fractionDigits: 2);

String percentText(Decimal v) => '${fmtThousands(v, fractionDigits: 2)}%';

const String _arabicIndic = '٠١٢٣٤٥٦٧٨٩';
const String _persian = '۰۱۲۳۴۵۶۷۸۹';

String normalizeDigits(String input) {
  final buf = StringBuffer();
  for (final rune in input.runes) {
    final ch = String.fromCharCode(rune);
    final ai = _arabicIndic.indexOf(ch);
    final pi = _persian.indexOf(ch);
    if (ai >= 0) {
      buf.write(ai);
    } else if (pi >= 0) {
      buf.write(pi);
    } else {
      buf.write(ch);
    }
  }
  return buf.toString();
}

/// يقرأ رقماً من نص المستخدم: أرقام عربية/فارسية، فواصل آلاف تُهمَل،
/// والفاصلة العشرية العربية (٫) والنقطة تُقبلان.
///
/// قاعدة الفاصلة الواحدة `,`:
///   - ثلاثة أرقام بعدها ⇒ فاصل آلاف  (1,500 → 1500)
///   - غير ذلك            ⇒ فاصلة عشرية (12,5 → 12.5)
Decimal? tryParseNumber(String raw) {
  var s = normalizeDigits(raw).trim();
  s = s.replaceAll('\u066C', '').replaceAll('\u00A0', '').replaceAll(' ', '');
  s = s.replaceAll('\u066B', '.');

  final commaCount = ','.allMatches(s).length;
  if (commaCount == 1 && !s.contains('.')) {
    final after = s.split(',').last;
    if (after.length != 3) {
      s = s.replaceAll(',', '.');
    } else {
      s = s.replaceAll(',', '');
    }
  } else {
    s = s.replaceAll(',', '');
  }

  if (s.isEmpty || s == '-' || s == '.' || s == '-.') return null;
  try {
    return Decimal.parse(s);
  } catch (_) {
    return null;
  }
}

/// خطأ حقل رقمي واحد أو null — منطق نقي قابل للاختبار الوحدوي.
/// فارغ = صفر (موثّق في التلميح). الاستثناء الوحيد للسالب: «growth»
/// (انكماش طلب مشروع). غير ذلك: نص غير رقمي أو سالب ⇒ خطأ مسمّى،
/// بدل تحويله صامتاً إلى صفر (خطر نزاهة).
String? numericFieldError({
  required String key,
  required String label,
  required String text,
}) {
  final t = text.trim();
  if (t.isEmpty) return null;
  final parsed = tryParseNumber(t);
  if (parsed == null) {
    return 'قيمة غير صالحة في حقل «$label»: «$text». اكتب رقماً فقط (مثال: 1250.50).';
  }
  if (parsed < Decimal.zero && key != 'growth') {
    return 'حقل «$label» لا يمكن أن يكون سالباً.';
  }
  return null;
}
