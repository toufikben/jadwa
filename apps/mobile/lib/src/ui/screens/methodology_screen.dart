import 'package:decimal/decimal.dart';
import 'package:flutter/material.dart';

import '../../engine/calc.dart';
import '../format.dart';
import '../widgets.dart';

class MethodologyScreen extends StatelessWidget {
  const MethodologyScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;

    Widget heading(String text) => Padding(
          padding: const EdgeInsets.only(top: 18, bottom: 6),
          child: Text(text,
              style:
                  const TextStyle(fontSize: 15, fontWeight: FontWeight.w800)),
        );

    Widget body(String text) => Padding(
          padding: const EdgeInsets.only(bottom: 8),
          child: Text(text,
              style: TextStyle(
                  fontSize: 13,
                  height: 1.7,
                  color: scheme.onSurfaceVariant)),
        );

    Widget bullet(String title, String text) => Padding(
          padding: const EdgeInsets.only(bottom: 10),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Padding(
                padding: const EdgeInsets.only(top: 5, left: 8),
                child: Icon(Icons.circle, size: 7, color: scheme.primary),
              ),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(title,
                        style: const TextStyle(
                            fontSize: 13, fontWeight: FontWeight.w700)),
                    Text(text,
                        style: TextStyle(
                            fontSize: 12.5,
                            height: 1.6,
                            color: scheme.onSurfaceVariant)),
                  ],
                ),
              ),
            ],
          ),
        );

    return Scaffold(
      appBar: AppBar(
        title: const Text('المنهجية والحدود',
            style: TextStyle(fontWeight: FontWeight.w700, fontSize: 18)),
      ),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(16, 4, 16, 32),
        children: [
          const InfoBanner(
            text: 'جدوى تحسب نموذجاً مالياً حتمياً من أرقامك أنت. '
                'لا تجلب أسعاراً ولا طلباً من السوق، ولا تُصدر «احتمال نجاح». '
                'كل رقم خارجي (معدّلات ضريبية، اشتراكات) معامل قانوني موثّق وقابل للتعديل.',
            icon: Icons.verified_outlined,
          ),
          heading('ماذا يحسب النموذج؟'),
          bullet('صافي القيمة الحالية (NPV)',
              'خصم التدفق الحر (EBITDA − الضريبة) على أفق الدراسة، '
              'ناقص الحاجة النقدية الابتدائية. يُحسب قبل خدمة الدين عمداً، '
              'لأن قرار الاستثمار يُقيَّم قبل قرار التمويل.'),
          bullet('معدّل العائد الداخلي (IRR)',
              'الجذر الشهري لمعادلة NPV = 0، ثم يُحوَّل سنوياً: '
              '(1 + r)¹² − 1. إن لم تعبر التدفقات الصفر يُعرض «لا يتقارب» بلا اختلاق رقم.'),
          bullet('فترة الاسترداد',
              'متى يعود للمالك ما دفعه من جيبه (الحاجة − القروض) من صافي النقد '
              'بعد خدمة الدين وسحب المالك. ليس «متى يعود إجمالي الاستثمار».'),
          bullet('مدى التمويل (Runway)',
              'النقد يبدأ من صفر بعد تمويل الحاجة الابتدائية؛ يُعرض أول شهر يصبح '
              'فيه النقد التراكمي سالباً. فجوة التمويل الابتدائية لها تحذير مستقل.'),
          bullet('TVA تمريرية',
              'المحصّل من الزبون يُحوَّل للخزينة، والمدفوع للمورد يُخصم؛ '
              'أثرها على النقد الشهري صفر (فرق التوقيت مُهمَل ومُعلَن).'),
          bullet('IFU ← IBS',
              'عند تجاوز سقف IFU يبقى المشروع في IFU حتى نهاية السنة، '
              'ثم ينتقل إلى النظام الحقيقي (IBS على الربح) بلا رجوع.'),
          bullet('السيناريوهات والحساسية',
              'يعرض التطبيق NPV عند فرضيات متشائمة/متفائلة (إزاحات الطلب والسعر '
              'والتكلفة من مدخلاتك)، وتحليل حساسية ±20% على سبعة متغيّرات مرتّباً '
              'بالأثر على NPV — كلها إعادة حساب حتمية على نفس المدخلات المعدَّلة.'),
          bullet('النسخة المجانية وPro',
              'الحساب الأساسي مجاني للأبد وحتى 3 مشاريع محفوظة، مع نسخ الملخص النصي. '
              'تصدير PDF والسيناريوهات والحساسية وجدول سداد القروض ومشاريع غير محدودة '
              'من ميزات Pro — بوابات واضحة معروضة قبل الشراء، لا مفاجآت بعد الدفع.'),
          heading('الدقة والحتمية'),
          body('كل الحسابات النقدية داخل المحرّك بدقة كسرية كاملة (Rational)، '
              'والتقريب مصرفي (ROUND_HALF_EVEN) إلى هللتين عند العرض فقط. '
              'المحرّك منقول حرفياً من محرّك Python المرجعي ومُختبَر ضد '
              'ثلاث حالات ذهبية مطابقة بالهللة.'),
          body('بصمة المدخلات (SHA-256) تُعرض في شاشة النتائج: أي تغيير في أي رقم '
              'يغيّر البصمة، فيمكنك التحقق أن النتيجة تخص أرقامك فعلاً.'),
          heading('تحقق خارجي: دراستان حقيقيتان منشورتان'),
          body('قارنّا مخرجات التطبيق بمدخلاتها المنشورة نفسها بدراستي جدوى '
              'نشرهما آخرون مستقلون عنّا. الإيرادات السنوية والاسترداد تطابقا، '
              'وفروقات NPV/IRR الباقية مفسّرة عددياً باختلاف اصطلاح التوقيت '
              '(خصم شهري عندنا مقابل خصم سنوي بنهاية السنة عند الدراستين) — '
              'أعدنا حساب تدفقات الدراستين بالاصطلاحين فتطابقت الأرقام.'),
          bullet('CEVITAL — تحويل البلاستيك (الجزائر، مذكرة ESC ‏2018)',
              'المنشور: NPV ‏1,542,061,820 دج عند خصم 5% وIRR ‏21.5% واسترداد '
              'الشهر 36. عندنا بالمدخلات نفسها: NPV ‏1,665,849,802.85 دج '
              '(الفرق +8% من الخصم الشهري وحده)، IRR ‏26.79% شهري — وبإعادة '
              'حساب تدفقات الدراسة شهرياً بشكل مستقل: 26.64%. الاسترداد: '
              'الشهر 36 في الحالتين.'),
          bullet('بلاستيك حيوي من قشر البرتقال — MSME (إندونيسيا، مقال محكّم ‏2023)',
              'المنشور: NPV ‏15,022,764.59 عند خصم 6% وIRR ‏84% سنوي واسترداد '
              '13.7 شهراً. عندنا: EBITDA مطابق حرفياً، NPV ‏15,583,026.40 '
              '(+3.7% من الخصم الشهري)، IRR ‏130.43% شهري (نفس التدفق '
              'باصطلاح شهري)، والاسترداد الشهر 14.'),
          heading('معدّلات الخصم الثلاثة'),
          for (final (key, rate, source) in kDiscountScenarios)
            bullet(
              switch (key) {
                'policy' => 'معدّل التوجيه',
                'reference' => 'الفائدة المرجعية',
                _ => 'الإيجار التمويلي',
              },
              '$source — ${percentText(Decimal.parse(rate).shift(2))}',
            ),
          heading('ما لا يفعله التطبيق'),
          bullet('لا يتنبأ بالسوق',
              'لا توجد بيانات سوق مضمّنة ولا نسب نجاح. النتائج انعكاس حتمي لفرضياتك.'),
          bullet('لا مونت كارلو في هذه النسخة',
              'المحرك المرجعي (Python) يحسب توزيعات مونت كارلو للسيناريوهات؛ '
              'تطبيق الهاتف يعرض الحتميات الثابتة فقط حالياً — فلا «احتمال» هنا.'),
          bullet('ليس نصيحة مالية أو ضريبية',
              'راجع محاسباً قبل أي قرار أو تصريح ضريبي.'),
          bullet('لا يحتاج إنترنت أو حساباً',
              'لا اتصال شبكي، ولا إرسال بيانات. آخر مدخلاتك محفوظة محلياً على جهازك فقط.'),
          heading('حقول مسجّلة لا تدخل الحساب (إفصاح)'),
          bullet('أيام التحصيل وأيام السداد',
              'تُسجَّل للتقرير فقط؛ المحرّك v2 لا يحسب بعد فرق توقيت التحصيل/السداد.'),
          bullet('أيام العمل في الشهر',
              'وصفية حالياً — لا تدخل أي معادلة في هذا الإصدار.'),
          heading('عن التطبيق'),
          body('الإصدار: $engineVersion • العملة: دينار جزائري (دج) • '
              'الأفق الافتراضي: 60 شهراً • RTL كامل.'),
        ],
      ),
    );
  }
}
