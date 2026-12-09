import 'package:shared_preferences/shared_preferences.dart';

/// حالة اشتراك Pro محلياً (بلا خادم): علمٌ يُضبط بعد شراء موثّق عبر
/// Google Play Billing عند تفعيله في المتجر. الإقفال هنا فعلي في الواجهة
/// والتخزين؛ التحقق من الإيصالات يأتي مع ربط Billing (انظر VALIDATION).
class Entitlement {
  static const String _kPro = 'jadwa.pro.v1';
  static const String _kFreePdfUsed = 'jadwa.free_pdf_used.v1';

  /// أي فشل تخزين (اختبارات بلا mock، وضع خاص...) ⇒ وضع مجاني آمن.
  static Future<bool> isPro() async {
    try {
      return (await SharedPreferences.getInstance()).getBool(_kPro) ?? false;
    } catch (_) {
      return false;
    }
  }

  static Future<void> setPro(bool value) async {
    try {
      await (await SharedPreferences.getInstance()).setBool(_kPro, value);
    } catch (_) {}
  }

  /// تصدير PDF المجاني الأول متاح مرة واحدة قبل الاشتراك.
  static Future<bool> freePdfAvailable() async {
    try {
      final used =
          (await SharedPreferences.getInstance()).getBool(_kFreePdfUsed) ??
              false;
      return !used;
    } catch (_) {
      return true;
    }
  }

  static Future<void> consumeFreePdf() async {
    try {
      await (await SharedPreferences.getInstance())
          .setBool(_kFreePdfUsed, true);
    } catch (_) {}
  }
}
