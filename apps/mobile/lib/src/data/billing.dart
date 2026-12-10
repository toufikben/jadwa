import 'dart:async';

import 'package:in_app_purchase/in_app_purchase.dart';

import 'entitlement.dart';

/// ربط Google Play Billing — اشتراكان (شهري/سنوي) + شراء مدى الحياة مرة واحدة.
/// المنتجات تُنشأ في Play Console بنفس المعرّفات؛ بلا متجر (تطوير/اختبار)
/// كل الاستعلامات تنهار بأمان إلى قوائم فارغة ولا تلمس Entitlement.
class ProBilling {
  static const String monthlyId = 'jadwa_pro_monthly';
  static const String yearlyId = 'jadwa_pro_yearly';
  static const String lifetimeId = 'jadwa_pro_lifetime';
  static const Set<String> productIds = {monthlyId, yearlyId, lifetimeId};

  static final InAppPurchase _iap = InAppPurchase.instance;
  static StreamSubscription<List<PurchaseDetails>>? _sub;
  static bool _listening = false;

  /// اشترك في تيار المشتريات مرة واحدة (يُستدعى من main).
  static void listen() {
    if (_listening) return;
    _listening = true;
    try {
      _sub ??= _iap.purchaseStream.listen(_onUpdates, onError: (_) {});
    } catch (_) {
      // بلا متجر/بلا إضافة — صامت.
    }
  }

  static Future<void> _onUpdates(List<PurchaseDetails> purchases) async {
    for (final p in purchases) {
      if (p.status == PurchaseStatus.purchased ||
          p.status == PurchaseStatus.restored) {
        await Entitlement.setPro(true);
        if (p.pendingCompletePurchase) {
          try {
            await _iap.completePurchase(p);
          } catch (_) {}
        }
      }
    }
  }

  static Future<List<ProductDetails>> loadProducts() async {
    try {
      if (!await _iap.isAvailable()) return const [];
      final resp = await _iap.queryProductDetails(productIds);
      return resp.productDetails;
    } catch (_) {
      return const [];
    }
  }

  static Future<bool> buy(String productId, List<ProductDetails> products) async {
    try {
      ProductDetails? pd;
      for (final p in products) {
        if (p.id == productId) {
          pd = p;
          break;
        }
      }
      if (pd == null) return false;
      final param = PurchaseParam(productDetails: pd);
      // في in_app_purchase 3.x كل الشراءات (اشتراكات أيضاً) تمر عبر buyNonConsumable.
      return await _iap.buyNonConsumable(purchaseParam: param);
    } catch (_) {
      return false;
    }
  }

  /// الاستعادة: النتائج تصل عبر التيار كحالات restored — نمهلها ثم نقرأ العلم.
  static Future<bool> restore() async {
    try {
      if (!await _iap.isAvailable()) return false;
      await _iap.restorePurchases();
      for (var i = 0; i < 12; i++) {
        if (await Entitlement.isPro()) return true;
        await Future<void>.delayed(const Duration(milliseconds: 400));
      }
      return await Entitlement.isPro();
    } catch (_) {
      return false;
    }
  }
}
