import 'package:flutter/material.dart';
import 'package:in_app_purchase/in_app_purchase.dart';

import '../data/billing.dart';

/// أسعار Pro المعروضة عند غياب أسعار المتجر (تُستبدل تلقائياً بأسعار
/// Play Billing الحقيقية متى توفّرت المنتجات في الكونسول — الأسعار
/// بالدولار كعملة قاعدة للمنتجات من 2026-12-12: 0.99 / 4.99 / 9.99).
const String kProPriceMonthly = '\$0.99/شهر';
const String kProPriceYearly = '\$4.99/سنة';
const String kProPriceLifetime = '\$9.99 مرة واحدة';

const List<String> _planIds = [
  ProBilling.monthlyId,
  ProBilling.yearlyId,
  ProBilling.lifetimeId,
];

Future<void> showProDialog(BuildContext context) {
  return showDialog<void>(
    context: context,
    builder: (ctx) => const _ProDialog(),
  );
}

class _ProDialog extends StatefulWidget {
  const _ProDialog();

  @override
  State<_ProDialog> createState() => _ProDialogState();
}

class _ProDialogState extends State<_ProDialog> {
  int _selected = 1; // السنوي افتراضياً (الأكثر توفيراً)
  List<ProductDetails> _products = const [];
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final ps = await ProBilling.loadProducts();
    if (mounted) setState(() => _products = ps);
  }

  String _priceFor(String id, String fallback) {
    for (final p in _products) {
      if (p.id == id) return p.price;
    }
    return fallback;
  }

  void _snack(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
  }

  Future<void> _buy() async {
    setState(() => _busy = true);
    final ok = await ProBilling.buy(_planIds[_selected], _products);
    if (!mounted) return;
    setState(() => _busy = false);
    if (ok) {
      Navigator.of(context).pop();
      _snack('أكمل الشراء في نافذة Google Play — سيُفعَّل Pro فور إتمامه.');
    } else {
      _snack('الشراء غير متاح حالياً على هذا الجهاز — يُفعَّل عند نشر التطبيق '
          'على متجر Google Play.');
    }
  }

  Future<void> _restore() async {
    setState(() => _busy = true);
    final ok = await ProBilling.restore();
    if (!mounted) return;
    setState(() => _busy = false);
    if (ok) {
      Navigator.of(context).pop();
      _snack('تمت استعادة اشتراك Pro بنجاح.');
    } else {
      _snack('لا يوجد شراء سابق مرتبط بهذا الحساب.');
    }
  }

  Widget _planRow(int index, String title, String subtitle, String fallbackPrice) {
    final selected = _selected == index;
    return InkWell(
      onTap: _busy ? null : () => setState(() => _selected = index),
      borderRadius: BorderRadius.circular(12),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(12),
          border: Border.all(
            color: selected
                ? Theme.of(context).colorScheme.primary
                : Theme.of(context).colorScheme.outlineVariant,
            width: selected ? 2 : 1,
          ),
        ),
        child: Row(
          children: [
            Icon(selected ? Icons.check_circle : Icons.circle_outlined,
                size: 22),
            const SizedBox(width: 10),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(title,
                      style: const TextStyle(fontWeight: FontWeight.w700)),
                  Text(subtitle,
                      style: const TextStyle(fontSize: 12)),
                ],
              ),
            ),
            Text(_priceFor(_planIds[index], fallbackPrice),
                style: const TextStyle(fontWeight: FontWeight.w800)),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('جدوى Pro'),
      content: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text('الحساب الأساسي يبقى مجانياً للأبد. '
                'Pro يفتح لك الإخراج والعمق:'),
            const SizedBox(height: 10),
            for (final benefit in const [
              'تصدير PDF رسمي للملخص (للبنك والمحاسب)',
              'مشاريع محفوظة بلا حدود (المجاني: 3)',
              'السيناريوهات وتحليل الحساسية الكامل',
              'جدول سداد القروض التفصيلي',
              'مونت كارلو عند إصداره في v3',
            ])
              Padding(
                padding: const EdgeInsets.only(bottom: 6),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Icon(Icons.check_circle_outline, size: 18),
                    const SizedBox(width: 8),
                    Expanded(child: Text(benefit)),
                  ],
                ),
              ),
            const SizedBox(height: 10),
            _planRow(0, 'شهري', 'إلغاء في أي وقت', kProPriceMonthly),
            const SizedBox(height: 8),
            _planRow(1, 'سنوي', 'وفّر 58% — الأكثر شيوعاً', kProPriceYearly),
            const SizedBox(height: 8),
            _planRow(2, 'مدى الحياة', 'دفعة واحدة، بلا اشتراك', kProPriceLifetime),
            const SizedBox(height: 8),
            const Text('تجربة مجانية 7 أيام عند الاشتراك الأول.',
                style: TextStyle(fontSize: 12)),
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: _busy ? null : () => Navigator.of(context).pop(),
          child: const Text('لاحقاً'),
        ),
        TextButton(
          onPressed: _busy ? null : _restore,
          child: const Text('استعادة الشراء'),
        ),
        FilledButton(
          onPressed: _busy ? null : _buy,
          child: Text(_busy ? 'جارٍ...' : 'اشترك الآن'),
        ),
      ],
    );
  }
}
