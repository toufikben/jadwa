import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:jadwa/src/engine/canonical.dart';
import 'package:jadwa/src/ui/source_inputs.dart';

/// يثبت أن بصمة التطبيق = بصمة المحرّك المرجعي لنفس المستند،
/// وأن أي تعديل على رقم يغيّر البصمة.
void main() {
  const cases = {
    'bakery': ['case_bakery_blida.dz.json'],
    'cafe': ['case_cafe_oran.dz.json'],
    'print': ['case_print_algiers.dz.json'],
  };

  Map<String, dynamic> readJson(String path) =>
      jsonDecode(File(path).readAsStringSync()) as Map<String, dynamic>;

  Map<String, String> currentFrom(Map<String, dynamic> raw) => {
        for (final f in kSourceFields)
          if (f.kind != FieldKind.flag) f.key: literalAt(raw, f.path) ?? '',
      };

  Map<String, dynamic> statesFrom(Map<String, dynamic> raw) => {
        'regime': readPath(raw, ['tax', 'regime']),
        'amountsAre': readPath(raw, ['tax', 'amounts_are']),
        'dayCount': readPath(raw, ['financing', 'day_count']),
        'vatRegistered': readPath(raw, ['tax', 'vat_registered']),
        'ifuEligible': readPath(raw, ['tax', 'ifu_eligible']),
        'casnosInOpex': readPath(raw, ['tax', 'casnos_in_opex']),
        'exemptionKeepsMinimum': readPath(raw, ['tax', 'exemption_keeps_minimum']),
      };

  for (final entry in cases.entries) {
    final presetKey = entry.key;
    final goldenName = entry.value.first;

    test('$presetKey: المستند غير المعدَّل يُعيد نفس الذهبي حرفياً', () {
      final preset = readJson('assets/presets/$presetKey.json');
      final raw = Map<String, dynamic>.from(preset['inputs'] as Map);
      final golden = readJson('../../data/golden/$goldenName');

      final doc = buildSourceInputs(
        template: raw,
        seeded: currentFrom(raw),
        current: currentFrom(raw),
        states: statesFrom(raw),
      );

      expect(doc, equals(raw), reason: 'التطبيع يجب ألا يغيّر المستند');
      expect(inputsHash(doc), golden['expected']['inputs_hash']);
    });
  }

  test('تعديل رقم واحد يغيّر البصمة', () {
    final preset = readJson('assets/presets/bakery.json');
    final raw = Map<String, dynamic>.from(preset['inputs'] as Map);
    final golden = readJson('../../data/golden/case_bakery_blida.dz.json');

    final seeded = currentFrom(raw);
    final current = Map<String, String>.from(seeded)..['price'] = '130';

    final doc = buildSourceInputs(
      template: raw,
      seeded: seeded,
      current: current,
      states: statesFrom(raw),
    );

    expect(readPath(doc, ['revenue', 'price_per_unit']), '130');
    expect(inputsHash(doc), isNot(golden['expected']['inputs_hash']));
  });

  test('حقل غير معدَّل يحتفظ بنصّه الحرفي (لا يُطبَّع)', () {
    final preset = readJson('assets/presets/bakery.json');
    final raw = Map<String, dynamic>.from(preset['inputs'] as Map);
    final seeded = currentFrom(raw);

    // المستخدم يعدّل حقل الإيجار فقط.
    final current = Map<String, String>.from(seeded)..['rent'] = '60000';
    final doc = buildSourceInputs(
      template: raw,
      seeded: seeded,
      current: current,
      states: statesFrom(raw),
    );

    expect(readPath(doc, ['capex', 'equipment']), '900000');
    expect(readPath(doc, ['revenue', 'price_per_unit']), '120');
    expect(readPath(doc, ['opex_fixed', 'rent_month']), '60000');
  });
}
