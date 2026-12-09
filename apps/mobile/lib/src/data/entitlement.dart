import 'package:shared_preferences/shared_preferences.dart';

/// حالة اشتراك Pro محلياً (بلا خادم): علمٌ يُضبط بعد شراء موثّق عبر
/// Google Play Billing عند تفعيله في المتجر. الإقفال هنا فعلي في الواجهة
/// والتخزين؛ التحقق من الإيصالات يأتي مع ربط Billing (انظر VALIDATION).
class Entitlement {
  static const String _kPro = 'jadwa.pro.v1';
  static const String _kFreePdfUsed = 'jadwa.free_pdf_used.v1';

  static Future<bool> isPro() async =>
      (await SharedPreferences.getInstance()).getBool(_kPro) ?? false;

  static Future<void> setPro(bool value) async =>
      (await SharedPreferences.getInstance()).setBool(_kPro, value);

  /// تصدير PDF المجاني الأول متاح مرة واحدة قبل الاشتراك.
  static Future<bool> freePdfAvailable() async {
    final used =
        (await SharedPreferences.getInstance()).getBool(_kFreePdfUsed) ??
            false;
    return !used;
  }

  static Future<void> consumeFreePdf() async =>
      (await SharedPreferences.getInstance()).setBool(_kFreePdfUsed, true);
}
