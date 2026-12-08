import 'dart:io';

import 'package:integration_test/integration_test_driver_extended.dart';

/// سائق اختبارات التكامل — يُستعمل مع `flutter drive` (خاصةً على Chrome).
/// يحفظ لقطات الشاشة التي يطلبها الاختبار في `screenshots/`.
Future<void> main() async {
  await integrationDriver(
    onScreenshot: (String name, List<int> bytes, [Map<String, Object?>? args]) async {
      final file = File('screenshots/$name.png');
      await file.parent.create(recursive: true);
      await file.writeAsBytes(bytes);
      return true;
    },
  );
}
