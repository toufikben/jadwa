import 'package:flutter/material.dart';

/// أسعار Pro المعروضة — تُستبدل بأسعار منتجات Play Billing عند فتح المتجر
/// (معرّفات المنتجات المقترحة: jadwa_pro_monthly / jadwa_pro_yearly /
/// jadwa_pro_lifetime). الأرقام هنا نصوص عرض فقط حتى يُفعَّل الدفع.
const String kProPriceMonthly = '600 دج/شهر';
const String kProPriceYearly = '4,900 دج/سنة';
const String kProPriceLifetime = '19,900 دج مرة واحدة';

Future<void> showProDialog(BuildContext context) {
  return showDialog<void>(
    context: context,
    builder: (ctx) => AlertDialog(
      title: const Text('جدوى Pro'),
      content: Column(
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
          const SizedBox(height: 8),
          Text('شهري: $kProPriceMonthly',
              style: const TextStyle(fontWeight: FontWeight.w700)),
          Text('سنوي: $kProPriceYearly (وفّر 32%)',
              style: const TextStyle(fontWeight: FontWeight.w700)),
          Text('مدى الحياة: $kProPriceLifetime',
              style: const TextStyle(fontWeight: FontWeight.w700)),
          const SizedBox(height: 6),
          const Text('تجربة مجانية 7 أيام عند الاشتراك الأول.',
              style: TextStyle(fontSize: 12)),
        ],
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(ctx).pop(),
          child: const Text('لاحقاً'),
        ),
        TextButton(
          onPressed: () {
            Navigator.of(ctx).pop();
            ScaffoldMessenger.of(ctx).showSnackBar(const SnackBar(
                content:
                    Text('استعادة الشراء تتفعّل تلقائياً بعد فتح المتجر.')));
          },
          child: const Text('استعادة الشراء'),
        ),
        FilledButton(
          onPressed: () {
            Navigator.of(ctx).pop();
            ScaffoldMessenger.of(ctx).showSnackBar(const SnackBar(
                content: Text(
                    'الدفع عبر Google Play قيد التفعيل قريباً — شكراً لدعمك جدوى!')));
          },
          child: const Text('اشترك الآن'),
        ),
      ],
    ),
  );
}
