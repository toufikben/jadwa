/// JSON قانوني (مفاتيح مرتّبة، بلا مسافات) + بصمة SHA-256 —
/// مطابق لـ `_canonical_json` + `inputs_hash` في بايثون بالضبط:
///   json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
library;

import 'dart:convert';

import 'package:crypto/crypto.dart';

String canonicalJson(dynamic value) {
  if (value is Map) {
    final keys = value.keys.map((k) => k.toString()).toList()..sort();
    final parts = keys.map((k) => '${jsonEncode(k)}:${canonicalJson(value[k])}');
    return '{${parts.join(',')}}';
  }
  if (value is List) {
    return '[${value.map(canonicalJson).join(',')}]';
  }
  return jsonEncode(value);
}

String sha256Hex(String input) => sha256.convert(utf8.encode(input)).toString();

/// بصمة الدخلات — تُستخدم للمقارنة مع `inputs_hash` في الحالات الذهبية.
String inputsHash(Map<String, dynamic> rawInputs) =>
    sha256Hex(canonicalJson(rawInputs));
