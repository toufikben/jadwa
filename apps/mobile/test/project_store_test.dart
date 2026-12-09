/// اختبارات وحدوية لمتجر المشاريع المتعددة: ترتيب، استبدال بالاسم،
/// إعادة تسمية، حذف، وترحيل من التخزين الأحادي القديم.
library;

import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:jadwa/src/data/project_store.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  setUp(() => SharedPreferences.setMockInitialValues({}));

  test('قائمة فارغة عند البداية', () async {
    expect(await ProjectStore.list(), isEmpty);
    expect(await ProjectStore.last(), isNull);
  });

  test('الأحدث أولاً + الاستبدال بالاسم نفسه', () async {
    await ProjectStore.upsert('أ', {'v': 1});
    await ProjectStore.upsert('ب', {'v': 2});
    var items = await ProjectStore.list();
    expect(items.map((e) => e.name).toList(), ['ب', 'أ']);

    await ProjectStore.upsert('أ', {'v': 3});
    items = await ProjectStore.list();
    expect(items.length, 2);
    expect(items.first.name, 'أ');
    expect(items.first.doc['v'], 3);
    expect((await ProjectStore.last())!.name, 'أ');
  });

  test('إعادة التسمية تنقل المستند وتصطدم بلا تكرار', () async {
    await ProjectStore.upsert('أ', {'v': 1});
    await ProjectStore.upsert('ب', {'v': 2});
    await ProjectStore.rename('أ', 'ج');
    var items = await ProjectStore.list();
    expect(items.map((e) => e.name).toList(), ['ج', 'ب']);
    expect(items.first.doc['v'], 1);

    await ProjectStore.rename('ب', 'ج');
    items = await ProjectStore.list();
    expect(items.length, 1);
    expect(items.first.name, 'ج');
  });

  test('الحذف يزيل العنصر فقط', () async {
    await ProjectStore.upsert('أ', {'v': 1});
    await ProjectStore.upsert('ب', {'v': 2});
    await ProjectStore.delete('أ');
    final items = await ProjectStore.list();
    expect(items.map((e) => e.name).toList(), ['ب']);
    await ProjectStore.delete('ب');
    expect(await ProjectStore.list(), isEmpty);
  });

  test('ترحيل من المفاتيح القديمة الأحادية', () async {
    SharedPreferences.setMockInitialValues({
      'jadwa.last_inputs.v1': jsonEncode({'x': 9}),
      'jadwa.last_name.v1': 'مشروع قديم',
    });
    final items = await ProjectStore.list();
    expect(items.length, 1);
    expect(items.first.name, 'مشروع قديم');
    expect(items.first.doc['x'], 9);
  });
}
