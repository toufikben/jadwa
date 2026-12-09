/// تحقق خارجي: حالتا جدوى حقيقيتان موثّقتان منشوراً (لا بيانات مختلقة).
///
/// الطبقة 1 (داخلية) تثبت تطابق Dart مع Python بالهللة. هذه الطبقة تسأل
/// سؤالاً آخر: هل يطابق محركُنا نتائجَ دراساتَ نشرها آخرون على مشاريع
/// حقيقية؟ التحويل من نموذج الدراسة إلى مدخلات المحرك موثّق أدناه مع
/// فروقات التوقيت/التقريب المتوقعة وحدود السماحية المبرَّرة.
///
/// الحالة A — مشروع CEVITAL (تحويل البلاستيك)، مذكرة ESC الجزائر 2018
/// (Baouche): استثمار 3,000,000 KDA، إيرادات 8,000,000 KDA تنمو 5%/سنة،
/// ضريبة 19%، خصم 5% ⇒ VAN منشور 1,542,061.82 KDA، TRI=21.5%،
/// استرداد مخصوم 3سنوات و3.4شهر (غير مخصوم ≈35.7 شهراً).
/// تحويلنا: المعدات 2.1 مليار دج/8سنوات + المباني 0.9 مليار/20سنة
/// (اهتلاك 307.5M/سنة مقابل 300M في حساب النتيجة المنشور — تناقض في
/// المصدر بين جدولي الاهتلاك 255M وحساب النتيجة 300M؛ الأثر <0.2%).
/// البنود شبه الثابتة في الدراسة (خدمات+متنوعة+مالية = 8.935% من الإيراد)
/// نُقلت إلى عمولة % من الإيراد لتنمو مع الإيراد كما في الدراسة، بدل
/// مصاريف ثابتة مسطّحة. النمو في الدراسة خطي (+5% من سنة الأساس) مقابل
/// هندسي في المحرك — فرق ≤1.3% من إيراد السنة الخامسة، مغطى بالسماحية.
/// الخصم الشهري (لا السنوي بنهاية السنة) يرفع PV ~2.4% — متوقع ومبرَّر.
///
/// الحالة B — بلاستيك حيوي من قشر البرتقال (MSME إندونيسيا، مقال محكّم):
/// استثمار 5,567,000 روبية، 120 قطعة/يوم × 24 يوماً × 750 روبية،
/// بلا ضريبة ولا اهتلاك في الدراسة ⇒ NPV منشور 15,022,764.59 عند 6%،
/// IRR=84% (باصطلاح سنوي)، استرداد «السنة الثانية» (13.7 شهراً بالاستيفاء).
/// في النص المستخرج من PDF فجوة 288,000 روبية/شهر بين البنود المفصّلة
/// والتدفق السنوي المنشور 4,887,936 (معادلات الصور غير قابلة للاستخراج)
/// — عوملت كمصروف شهري «أخرى» لتطابق التدفق المنشور حرفياً، موثّقة هنا.
/// الـ IRR الشهري الحقيقي (~130% سنوياً) يختلف عن 84% السنوي لاختلاف
/// اصطلاح التوقيت لا لخطأ حسابي — وNPV بخصم شهري أعلى ~3.7% لنفس السبب.
library;

import 'package:decimal/decimal.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:jadwa/src/engine/calc.dart';
import 'package:jadwa/src/engine/models.dart';

Decimal _d(String s) => Decimal.parse(s);

FinancialInputs _cevitalInputs() => FinancialInputs(
      horizonMonths: 60,
      rampUpMonths: 0,
      discountRateAnnual: _d('0.05'),
      capex: Capex(
        equipment: _d('2100000000'),
        fitOut: _d('900000000'),
        vehicles: Decimal.zero,
        permits: Decimal.zero,
        contingencyPct: _d('0'),
        equipmentLifeYears: 8,
        fitOutLifeYears: 20,
      ),
      workingCapital: WorkingCapital(),
      opexFixed: OpexFixed(salariesMonth: _d('564500')),
      opexVariable: OpexVariable(
        unitCost: _d('843835.6164383562'),
        commissionPct: _d('0.08935'),
      ),
      revenue: Revenue(
        pricePerUnit: _d('1095890.4109589041'),
        unitsMonth1: _d('594.8220724126596'),
        growthPctMonth: _d('0.0040741237836483535'),
        maturityMonth: 60,
        seasonality: List<Decimal>.filled(12, Decimal.one, growable: false),
        workingDaysMonth: 30,
      ),
      financing: Financing(ownEquity: _d('3000000000')),
      tax: TaxRegime(
        regime: 'ibs',
        activityKind: 'industry',
        ifuEligible: false,
        ibsRate: _d('0.19'),
        vatRate: _d('0.19'),
        vatRegistered: true,
        amountsAre: 'HT',
        casnosAnnual: _d('0'),
        casnosInOpex: false,
      ),
    );

FinancialInputs _bioplasticInputs() => FinancialInputs(
      horizonMonths: 60,
      rampUpMonths: 0,
      discountRateAnnual: _d('0.06'),
      capex: Capex(
        equipment: _d('5567000'),
        fitOut: Decimal.zero,
        vehicles: Decimal.zero,
        permits: Decimal.zero,
        contingencyPct: _d('0'),
        equipmentLifeYears: 5,
        fitOutLifeYears: 10,
      ),
      workingCapital: WorkingCapital(),
      opexFixed: OpexFixed(
        utilitiesMonth: _d('82272'),
        otherMonth: _d('288000'),
      ),
      opexVariable: OpexVariable(unitCost: _d('480')),
      revenue: Revenue(
        pricePerUnit: _d('750'),
        unitsMonth1: _d('2880'),
        growthPctMonth: _d('0'),
        maturityMonth: 12,
        seasonality: List<Decimal>.filled(12, Decimal.one, growable: false),
        workingDaysMonth: 24,
      ),
      financing: Financing(ownEquity: _d('5567000')),
      // الدراسة الإندونيسية بلا CASNOS/ضريبة — صفّر الافتراضي الجزائري.
      tax: TaxRegime(
        regime: 'exempt',
        casnosAnnual: _d('0'),
        casnosInOpex: false,
      ),
    );

double _sum12(FinancialOutputs o, Decimal Function(MonthlyRow) f) {
  var s = 0.0;
  for (final r in o.monthly.take(12)) {
    s += f(r).toDouble();
  }
  return s;
}

void main() {
  test('حالة حقيقية A — CEVITAL: VAN/TRI/استرداد مقابل المنشور', () {
    final out = compute(_cevitalInputs());
    final revY1 = _sum12(out, (r) => r.revenue);
    final ebitdaY1 = _sum12(out, (r) => r.ebitda);
    // ignore: avoid_print
    print('CEVITAL app: revY1=$revY1 ebitdaY1=$ebitdaY1 npv=${out.npv} '
        'irr=${out.irr} payback=${out.paybackMonth}');
    // إيراد السنة الأولى مضبوط بالمعايرة: 8,000,000 KDA = 8.0e9 DZD.
    expect(revY1, closeTo(8.0e9, 8.0e7));
    // EBITDA منشور 1,118,425.68 KDA (فرق CNAS الإضافي −0.16%).
    expect(ebitdaY1, closeTo(1.11842568e9, 2.2e7));
    // VAN منشور 1,542,061.82 KDA عند 5%؛ الخصم الشهري يرفعه قليلاً.
    final npv = out.npv.toDouble();
    expect(npv, inInclusiveRange(0.85 * 1.54206182e9, 1.20 * 1.54206182e9));
    // TRI منشور 21.5% باصطلاح سنوي بنهاية السنة. بتدفقات شهرية (اصطلاح
    // التطبيق) نفس أرقام الدراسة تعطي 26.64% — تحققنا منه مستقلاً بحساب
    // خارجي، والتطبيق يعطي 26.79% (فرق نمو هندسي/خطي). النطاق إذاً حول
    // القيمة الشهرية المتوقعة لا السنوية.
    expect(out.irr, isNotNull);
    expect(out.irr!.toDouble(), inInclusiveRange(0.24, 0.29));
    // استرداد غير مخصوم من التدفقات المنشورة ≈ 35.7 شهراً ⇒ الشهر 36.
    expect(out.paybackMonth, inInclusiveRange(33, 39));
  });

  test('حالة حقيقية B — بلاستيك حيوي MSME: NPV/استرداد مقابل المنشور', () {
    final out = compute(_bioplasticInputs());
    final revY1 = _sum12(out, (r) => r.revenue);
    final ebitdaY1 = _sum12(out, (r) => r.ebitda);
    // ignore: avoid_print
    print('BIOPLASTIC app: revY1=$revY1 ebitdaY1=$ebitdaY1 npv=${out.npv} '
        'irr=${out.irr} payback=${out.paybackMonth}');
    expect(revY1, closeTo(25920000.0, 259200.0));
    // تدفق سنوي منشور 4,887,936 (EBITDA = CF هنا لغياب الضريبة/الدين).
    expect(ebitdaY1, closeTo(4887936.0, 48879.0));
    // NPV منشور 15,022,764.59 عند 6% سنوياً؛ الشهري أعلى ~3.7%.
    final npv = out.npv.toDouble();
    expect(npv, inInclusiveRange(0.95 * 15022764.59, 1.12 * 15022764.59));
    // الاسترداد: الشهر 14 بالحساب الشهري (13.7 بالاستيفاء السنوي).
    expect(out.paybackMonth, inInclusiveRange(13, 15));
    // IRR الشهري الاصطلاحي ≈130% مقابل 84% سنوياً — فرق اصطلاح موثّق.
    expect(out.irr, isNotNull);
    expect(out.irr!.toDouble(), inInclusiveRange(1.05, 1.55));
  });
}
