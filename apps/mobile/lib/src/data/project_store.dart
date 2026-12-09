import 'dart:convert';

import 'package:shared_preferences/shared_preferences.dart';

import '../engine/models.dart';

/// تخزين محلي بلا حساب ولا شبكة: آخر مدخلات محفوظة على الجهاز.
class ProjectStore {
  static const String _kInputs = 'jadwa.last_inputs.v1';
  static const String _kName = 'jadwa.last_name.v1';

  static Future<void> save(String name, FinancialInputs inputs) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_kInputs, jsonEncode(inputs.toJson()));
    await prefs.setString(_kName, name);
  }

  /// حفظ مستند المصدر الحرفي (لا `toJson` المُطبَّع) — هكذا تبقى بصمة
  /// المدخلات بعد إعادة التحميل مطابقة لبصمة ما عرضه التطبيق أول مرة.
  static Future<void> saveRaw(String name, Map<String, dynamic> doc) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_kInputs, jsonEncode(doc));
    await prefs.setString(_kName, name);
  }

  static Future<({String name, FinancialInputs inputs, Map<String, dynamic> rawInputs})?>
      load() async {
    final prefs = await SharedPreferences.getInstance();
    final raw = prefs.getString(_kInputs);
    if (raw == null) return null;
    try {
      final j = jsonDecode(raw) as Map<String, dynamic>;
      return (
        name: prefs.getString(_kName) ?? 'مشروعي',
        inputs: FinancialInputs.fromJson(j),
        rawInputs: j,
      );
    } catch (_) {
      return null;
    }
  }
}
