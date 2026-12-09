import 'dart:convert';

import 'package:shared_preferences/shared_preferences.dart';

import '../engine/models.dart';

/// مشروع محفوظ واحد: اسم فريد (مفتاح) + مستند مدخلات حرفي + زمن آخر حفظ.
class SavedProject {
  final String id;
  final String name;
  final Map<String, dynamic> doc;
  final int updatedAt;

  const SavedProject({
    required this.id,
    required this.name,
    required this.doc,
    required this.updatedAt,
  });

  Map<String, dynamic> toJson() =>
      {'id': id, 'name': name, 'doc': doc, 'updatedAt': updatedAt};

  factory SavedProject.fromJson(Map<String, dynamic> j) => SavedProject(
        id: (j['id'] as String?) ?? (j['name'] as String?) ?? 'مشروعي',
        name: (j['name'] as String?) ?? 'مشروعي',
        doc: Map<String, dynamic>.from(j['doc'] as Map),
        updatedAt: (j['updatedAt'] as num?)?.toInt() ?? 0,
      );
}

/// تخزين محلي بلا حساب ولا شبكة: مشاريع محفوظة متعددة (الأحدث في المقدمة)،
/// مع ترحيل تلقائي من التخزين الأحادي القديم (`jadwa.last_*`).
class ProjectStore {
  static const String _kIndex = 'jadwa.projects.v2';
  static const String _kLegacyInputs = 'jadwa.last_inputs.v1';
  static const String _kName = 'jadwa.last_name.v1';

  static Future<List<SavedProject>> list() async {
    final prefs = await SharedPreferences.getInstance();
    final raw = prefs.getString(_kIndex);
    if (raw != null) {
      try {
        final arr = jsonDecode(raw) as List;
        final out = [
          for (final e in arr)
            SavedProject.fromJson(Map<String, dynamic>.from(e as Map))
        ];
        out.sort((a, b) => b.updatedAt.compareTo(a.updatedAt));
        return out;
      } catch (_) {
        return <SavedProject>[];
      }
    }
    // ترحيل: نسخة قديمة أحادية → قائمة بعنصر واحد.
    final legacy = prefs.getString(_kLegacyInputs);
    if (legacy == null) return <SavedProject>[];
    try {
      final doc = jsonDecode(legacy) as Map<String, dynamic>;
      final name = prefs.getString(_kName) ?? 'مشروعي';
      final entry =
          SavedProject(id: name, name: name, doc: doc, updatedAt: 0);
      await _saveIndex(prefs, [entry]);
      return [entry];
    } catch (_) {
      return <SavedProject>[];
    }
  }

  static Future<void> _saveIndex(
      SharedPreferences prefs, List<SavedProject> items) async {
    await prefs.setString(
        _kIndex, jsonEncode([for (final e in items) e.toJson()]));
  }

  /// طابع زمني متزايد صراحة (حتى داخل نفس الميلي ثانية) لترتيب ثابت.
  static int _nextStamp(List<SavedProject> items) {
    final now = DateTime.now().millisecondsSinceEpoch;
    if (items.isEmpty) return now;
    final newest = items.first.updatedAt;
    return now <= newest ? newest + 1 : now;
  }

  static Future<void> upsert(String name, Map<String, dynamic> doc) async {
    final prefs = await SharedPreferences.getInstance();
    final items = await list();
    items.removeWhere((e) => e.name == name);
    items.insert(
        0,
        SavedProject(
            id: name,
            name: name,
            doc: doc,
            updatedAt: _nextStamp(items)));
    await _saveIndex(prefs, items);
    // توافق خلفي: أبقِ المفاتيح القديمة محدّثة (load() القديم يقرأها).
    await prefs.setString(_kLegacyInputs, jsonEncode(doc));
    await prefs.setString(_kName, name);
  }

  static Future<void> delete(String id) async {
    final prefs = await SharedPreferences.getInstance();
    final items = await list();
    items.removeWhere((e) => e.id == id);
    await _saveIndex(prefs, items);
  }

  static Future<void> rename(String id, String newName) async {
    final prefs = await SharedPreferences.getInstance();
    final items = await list();
    final idx = items.indexWhere((e) => e.id == id);
    if (idx < 0) return;
    final old = items[idx];
    items.removeWhere((e) => e.id == id || e.name == newName);
    items.insert(
        0,
        SavedProject(
            id: newName,
            name: newName,
            doc: old.doc,
            updatedAt: _nextStamp(items)));
    await _saveIndex(prefs, items);
  }

  static Future<SavedProject?> last() async {
    final items = await list();
    return items.isEmpty ? null : items.first;
  }

  static Future<void> save(String name, FinancialInputs inputs) =>
      upsert(name, inputs.toJson());

  /// حفظ مستند المصدر الحرفي (لا `toJson` المُطبَّع) — هكذا تبقى بصمة
  /// المدخلات بعد إعادة التحميل مطابقة لبصمة ما عرضه التطبيق أول مرة.
  static Future<void> saveRaw(String name, Map<String, dynamic> doc) =>
      upsert(name, doc);

  static Future<
      ({String name, FinancialInputs inputs, Map<String, dynamic> rawInputs})?>
      load() async {
    final entry = await last();
    if (entry == null) return null;
    try {
      return (
        name: entry.name,
        inputs: FinancialInputs.fromJson(entry.doc),
        rawInputs: entry.doc,
      );
    } catch (_) {
      return null;
    }
  }
}
