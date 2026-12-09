import 'package:decimal/decimal.dart';
import 'package:flutter/material.dart';

import '../../data/entitlement.dart';
import '../../data/project_store.dart';
import '../../engine/calc.dart';
import '../../engine/canonical.dart';
import '../../engine/models.dart';
import '../format.dart';
import '../source_inputs.dart';
import '../whatif.dart';
import '../widgets.dart';
import 'results_screen.dart';

class InputsScreen extends StatefulWidget {
  final FinancialInputs initial;
  final String projectName;
  final bool persist;

  /// مستند المدخلات الأصلي (حرفي) عند التحميل من قالب أو مشروع محفوظ.
  final Map<String, dynamic>? sourceInputs;

  const InputsScreen({
    super.key,
    required this.initial,
    required this.projectName,
    this.persist = true,
    this.sourceInputs,
  });

  @override
  State<InputsScreen> createState() => _InputsScreenState();
}

class _InputsScreenState extends State<InputsScreen> {
  final Map<String, TextEditingController> _c = {};
  late final List<TextEditingController> _season;

  /// نصّ كل حقل عند التهيئة — لكشف ما عدّله المستخدم.
  final Map<String, String> _seeded = {};

  /// تسمية كل حقل رقمي (تُسجَّل من `_num` أثناء البناء) — لرسائل الخطأ الدقيقة.
  final Map<String, String> _labels = {};

  /// مساعدة ميدانية لكل حقل رقمي: (تلميح قصير تحت الحقل، شرح مفصّل في الحوار)
  /// — بلغة بسيطة للمستعمل غير الخبير، مع مثال عددي حيث ينفع.
  static const Map<String, (String, String)> _fieldHelp = {
    'horizon': (
      'عادة 60 شهراً (5 سنوات)',
      'الأفق هو مدة التوقع التي نحسب عليها التدفقات سنةً بعد سنة.\n'
          '60 شهراً هي الأكثر شيوعاً في دراسات الجدوى.\n'
          'مثال: معدات تعيش 5 سنوات ⇒ أفق 60 شهراً.'
    ),
    'ramp': (
      'أول الأشهر أضعف ثم تصعد المبيعات',
      'في بداية أي مشروع تكون المبيعات منخفضة ثم تتصاعد حتى الاستقرار.\n'
          'اكتب عدد أشهر هذا الصعود التدريجي. 0 تعني الانطلاق بكامل الطاقة من الشهر الأول.'
    ),
    'discount': (
      'النسبة التي تطلبها مقابل تأجيل الربح',
      'معدّل الخصم يحوّل المبالغ المستقبلية إلى قيمتها اليوم.\n'
          'الافتراضي 5.74% (المعدل المرجعي). اكتبه كنسبة مئوية: 10 تعني 10%.'
    ),
    'ownerDraw': (
      'ما تسحبه لنفسك شهرياً من المشروع',
      'المبلغ الذي تسحبه من ربح المشروع كل شهر لمعيشتك.\n'
          'ليس مصروفاً ضريبياً، لكنه يخرج نقداً فيؤثر في السيولة.'
    ),
    'equipment': (
      'المعدات الأساسية (فرن، آلات...)',
      'ثمن المعدات التي تنتج بها: الفرن، الآلات، التجهيزات المهنية.\n'
          'مثال: فرن مخبزة بـ 1,687,600 دج.'
    ),
    'fitOut': (
      'تهيئة وتجهيز المحل قبل الافتتاح',
      'أشغال المحل: دهان، كهرباء، سباكة، ديكور.\n'
          'كل ما تدفعه مرة واحدة قبل أول بيع.'
    ),
    'vehicles': (
      'وسيلة نقل يشتريها المشروع',
      'ثمن سيارة أو دراجة للمشروع. كراء النقل المتكرر يُحتسب في المصاريف الشهرية، لا هنا.'
    ),
    'permits': (
      'تراخيص ورسوم الانطلاق',
      'السجل التجاري، التراخيص، الشهادات، ومصاريف الانطلاق الإدارية.'
    ),
    'depositMonths': (
      'أشهر كراء تُدفع ضماناً مقدماً',
      'صاحب المحل يطلب غالباً 1 إلى 3 أشهر مقدماً عند التوقيع.\n'
          'تُحسب ضمن رأس المال الابتدائي. اكتب 0 إن لم يوجد ضمان.'
    ),
    'contingency': (
      'احتياطي لمواجهة المفاجآت (%)',
      'نسبة تضاف لكلفة الانطلاق احتياطاً للغلاء أو المصاريف المنسية.\n'
          '10% شائعة. اكتب 10 تعني 10%.'
    ),
    'eqLife': (
      'كم سنة تعيش المعدات؟',
      'العمر الإنتاجي المتوقع للمعدات. يستعمل لحساب الاهتلاك السنوي وخصمه ضريبياً.\n'
          'مثال: فرن يعيش 8 سنوات.'
    ),
    'fitLife': (
      'كم سنة تعيش التهيئة؟',
      'العمر المتوقع لأشغال التهيئة قبل التجديد. غالباً 10 سنوات.'
    ),
    'vehLife': (
      'كم سنة تعيش وسيلة النقل؟',
      'العمر الإنتاجي لوسيلة النقل لأغراض الاهتلاك.'
    ),
    'initialStock': (
      'بضاعة مشتَرة قبل أول بيع',
      'قيمة المخزون الأولي: مواد أولية وبضاعة جاهزة قبل الانطلاق.'
    ),
    'cashBuffer': (
      'أشهر مصاريف تبقى نقداً احتياطياً',
      'سيولة أمان في الصندوق لتغطية أسابيع ضعيفة.\n'
          'مثال: 2 تعني احتفاظاً بمصاريف شهرين.'
    ),
    'receivableDays': (
      'أجل تحصيل الزبائن (أيام)',
      'متوسط الأيام بين البيع والدفع الفعلي من الزبون.\n'
          'إفصاح: هذا الحقل مسجّل للتقرير ولا يدخل حساب النقد في هذه النسخة (v2) — كما في المنهجية.'
    ),
    'payableDays': (
      'أجل السداد للموردين (أيام)',
      'متوسط الأيام بين استلام البضاعة ودفع ثمنها للمورد.\n'
          'إفصاح: مسجّل فقط في هذه النسخة ولا يدخل الحساب (v2).'
    ),
    'rent': (
      'كراء المحل كل شهر',
      'الإيجار الشهري للمحل أو المخزن. ضمان الأشهر الأولى يُكتب منفصلاً في «رأس المال الابتدائي».'
    ),
    'salaries': (
      'رواتب الفريق شهرياً (قبل CNAS)',
      'مجموع رواتب العمال قبل اشتراكات المشغّل.\n'
          'التطبيق يضيف حصة المشغّل CNAS تلقائياً (افتراضياً 26% من الرواتب).'
    ),
    'utilities': (
      'كهرباء وماء وهاتف شهرياً',
      'فواتير الطاقة والاتصالات الشهرية بمعدلها المتوسط.'
    ),
    'insurance': (
      'تأمينات المشروع سنوياً',
      'أقساط السنة الواحدة: تأمين المحل والمعدات والمسؤولية المدنية.\n'
          'يوزّعها الحساب على الأشهر.'
    ),
    'admin': (
      'مصاريف إدارية شهرية',
      'محاسب، قرطاسية، نقل إداري، اشتراكات صغيرة... كل ما لا يدخل في بند آخر.'
    ),
    'other': (
      'مصاريف ثابتة أخرى شهرية',
      'أي مصروف شهري ثابت لا ينطبق عليه بند آخر أعلاه.'
    ),
    'unitCost': (
      'تكلفة صنع الوحدة الواحدة',
      'كم تكلّفك صناعة وحدة واحدة من المواد الأساسية (قبل التغليف والتوصيل).\n'
          'مثال: رغيف موادّه الأولية بـ 30 دج.'
    ),
    'packaging': (
      'تغليف كل وحدة',
      'كيس أو علبة أو ملصق لكل وحدة تبيعها.'
    ),
    'delivery': (
      'توصيل كل وحدة للزبون',
      'كلفة إيصال الوحدة إن كنت تتكفل بالتوصيل.'
    ),
    'commission': (
      'عمولة وسيط/منصة (%)',
      'نسبة يأخذها وسيط أو منصة من كل عملية بيع.\n'
          'مثال: 5 تعني 5% من ثمن البيع.'
    ),
    'price': (
      'ثمن بيع الوحدة للزبون',
      'السعر الذي يدفعه الزبون مقابل وحدة واحدة. مثال: رغيف بـ 50 دج.\n'
          'تنبيه: يجب أن يفوق التكلفة المتغيرة، وإلا كانت كل عملية بيع خسارة — وسيحذّرك التطبيق.'
    ),
    'units': (
      'وحدات متوقعة في الشهر الأول',
      'كم وحدة تتوقع بيعها في الشهر الأول؟ كن واقعياً: الشهر الأول غالباً الأضعف.\n'
          'النمو الشهري (الحقل التالي) يرفع هذا الرقم تدريجياً.'
    ),
    'growth': (
      'نمو المبيعات كل شهر (%)',
      'نسبة زيادة الوحدات شهرياً حتى شهر الاستقرار.\n'
          'مثال: 5 تعني ‎+5%‎ كل شهر. يجوز أن تكون سالبة إن توقعت تراجع الطلب.'
    ),
    'maturity': (
      'الشهر الذي يستقر عنده الطلب',
      'بعد هذا الشهر تتوقف الوحدات عن النمو وتبقى على مستواها (مع حركة الموسمية فقط).'
    ),
    'workingDays': (
      'أيام عمل فعلية في الشهر',
      'عدد أيام العمل الحقيقية (مثلاً 26 يوماً مع راحة أسبوعية).\n'
          'إفصاح: وصفي في هذه النسخة ولا يدخل أي معادلة.'
    ),
    'unitLabel': (
      'اسم ما تبيعه',
      'كلمة تظهر في الجداول بدل «وحدة»: رغيف، كوب، مطبوعة... اختيارية.'
    ),
    'ownEquity': (
      'ما تدفعه من جيبك',
      'مساهمتك الشخصية في تمويل الانطلاق.\n'
          'مجموع التمويل (مالك + قروض) يجب أن يغطي الحاجة الابتدائية، وإلا ظهر تحذير فجوة التمويل.'
    ),
    'loanPrincipal': (
      'قرض بنكي للمشروع',
      'المبلغ الذي يقرضه البنك. يحتاج مدة بالأشهر وإلا رفض التطبيق الحساب.'
    ),
    'loanRate': (
      'فائدة القرض السنوية (%)',
      'معدل الفائدة السنوي على القرض البنكي قبل أي دعم.'
    ),
    'subsidy': (
      'دعم الدولة للفائدة (%)',
      'نسبة تخفيض الفائدة في إطار أجهزة الدعم (ANADE/ANGEM...).\n'
          'مثال: دعم 50% يعني تدفع نصف الفائدة فقط.'
    ),
    'loanTerm': (
      'مدة سداد القرض (شهر)',
      'الأجل الكلي للقرض شاملاً فترة الإمهال إن وُجدت.'
    ),
    'loanGrace': (
      'إمهال قبل أول قسط (شهر)',
      'أشهر السماح قبل بدء السداد. الفائدة خلالها تُرسمل على الأصل.\n'
          'يجب أن تكون أصغر من مدة القرض.'
    ),
    'softPrincipal': (
      'قرض ميسّر أو صفر فائدة',
      'قروض أجهزة الدعم (ANADE/ANGEM/CNAC) بفائدة مخفضة أو صفرية، إضافة للقرض البنكي.'
    ),
    'softRate': (
      'فائدة القرض الميسّر (%)',
      'غالباً 0% (قرض بلا فائدة) أو نسبة مخفضة.'
    ),
    'softTerm': (
      'مدة القرض الميسّر (شهر)',
      'أجل سداد القرض الميسّر شاملاً إمهاله.'
    ),
    'softGrace': (
      'إمهال القرض الميسّر (شهر)',
      'فترة السماح قبل أول قسط للميسّر. غالباً 18 شهراً في أجهزة الدعم.'
    ),
    'ifuRate': (
      'معدل IFU على الإيراد (%)',
      'الضريبة الجزافية تُحسب كنسبة من رقم الأعمال.\n'
          'الافتراضي 5% لنشاطات البيع — تحقق من جدول CIDTA لنشاطك.'
    ),
    'ifuCeiling': (
      'سقف إيراد سنوي لـ IFU (دج)',
      'إن تجاوز إيرادك السنوي هذا السقف انتقلت تلقائياً إلى النظام الحقيقي IBS (سيظهر تحذير).\n'
          'الافتراضي 8,000,000 دج.'
    ),
    'ifuMinimum': (
      'حد أدنى سنوي لـ IFU (دج)',
      'تدفعه حتى لو كان إيرادك ضعيفاً. الافتراضي 30,000 دج/سنة.'
    ),
    'ibsRate': (
      'معدل IBS على الربح (%)',
      'النظام الحقيقي: ضريبة على الربح بعد التكاليف والاهتلاك. الافتراضي 26%.'
    ),
    'ibsMinimum': (
      'حد أدنى سنوي لـ IBS (دج)',
      'يدفع حتى في سنوات الخسارة. الافتراضي 10,000 دج/سنة.'
    ),
    'vatRate': (
      'معدل TVA (%)',
      'الافتراضي 19%. تُجمع من الزبون وتُحوّل للخزينة؛ أثرها النقدي في نموذجنا صفر (فرق التوقيت مهمَل ومعلن في المنهجية).'
    ),
    'cnas': (
      'اشتراك CNAS للمشغّل (%)',
      'حصة المشغّل من الضمان الاجتماعي على الرواتب. الافتراضي 26%.\n'
          'يحسبها التطبيق تلقائياً فوق الرواتب ويُظهرها في التحذيرات.'
    ),
    'casnos': (
      'اشتراك CASNOS السنوي (دج)',
      'اشتراك المسير المستقل — يُدفع حتى لو خسر المشروع.\n'
          'الافتراضي 43,200 دج/سنة.'
    ),
    'exemptionMonths': (
      'أشهر الإعفاء الضريبي',
      'فترة إعفاء أجهزة الدعم من تاريخ الانطلاق.\n'
          'انتبه للزر أسفله: الحد الأدنى قد يبقى مستحقاً أثناء الإعفاء.'
    ),
    'activityKind': (
      'نوع النشاط الجبائي',
      'مثلاً: goods_trade للبيع التجاري.\n'
          'يؤثر في أهلية IFU قانوناً. اتركه افتراضياً إن لم تكن متأكداً وراجع محاسباً.'
    ),
    'seasonality': (
      '1.0 = شهر عادي',
      'عامل موسمية لكل شهر: 1.2 تعني شهراً أقوى بـ 20% (موسم وازدحام)، 0.8 أضعف من العادي.\n'
          'اتركها كلها 1 إن لم يكن لمشروعك موسمية واضحة.'
    ),
  };

  String _regime = 'ifu';
  String _amountsAre = 'TTC';
  String _dayCount = 'ACT/365';
  bool _ifuEligible = true;
  bool _vatRegistered = false;
  bool _casnosInOpex = true;
  bool _exemptionKeepsMinimum = true;

  @override
  void initState() {
    super.initState();
    _seed(widget.initial);
  }

  @override
  void dispose() {
    for (final controller in _c.values) {
      controller.dispose();
    }
    for (final controller in _season) {
      controller.dispose();
    }
    super.dispose();
  }

  void _seed(FinancialInputs p) {
    void put(String key, String value) =>
        _c[key] = TextEditingController(text: value);
    String pc(Decimal fraction) =>
        plainNum(fraction.shift(2)); // كسر ← نسبة مئوية (×100)

    put('horizon', '${p.horizonMonths}');
    put('ramp', '${p.rampUpMonths}');
    put('discount', pc(p.discountRateAnnual));
    put('ownerDraw', plainNum(p.ownerDrawMonth));

    put('equipment', plainNum(p.capex.equipment));
    put('fitOut', plainNum(p.capex.fitOut));
    put('vehicles', plainNum(p.capex.vehicles));
    put('permits', plainNum(p.capex.permits));
    put('depositMonths', '${p.capex.depositMonths}');
    put('contingency', pc(p.capex.contingencyPct));
    put('eqLife', '${p.capex.equipmentLifeYears}');
    put('fitLife', '${p.capex.fitOutLifeYears}');
    put('vehLife', '${p.capex.vehiclesLifeYears}');

    put('initialStock', plainNum(p.workingCapital.initialStock));
    put('receivableDays', '${p.workingCapital.receivableDays}');
    put('payableDays', '${p.workingCapital.payableDays}');
    put('cashBuffer', '${p.workingCapital.cashBufferMonths}');

    put('rent', plainNum(p.opexFixed.rentMonth));
    put('salaries', plainNum(p.opexFixed.salariesMonth));
    put('utilities', plainNum(p.opexFixed.utilitiesMonth));
    put('insurance', plainNum(p.opexFixed.insuranceYear));
    put('admin', plainNum(p.opexFixed.adminMonth));
    put('other', plainNum(p.opexFixed.otherMonth));

    put('unitCost', plainNum(p.opexVariable.unitCost));
    put('packaging', plainNum(p.opexVariable.packagingUnit));
    put('delivery', plainNum(p.opexVariable.deliveryUnit));
    put('commission', pc(p.opexVariable.commissionPct));

    put('price', plainNum(p.revenue.pricePerUnit));
    put('units', plainNum(p.revenue.unitsMonth1));
    put('growth', pc(p.revenue.growthPctMonth));
    put('maturity', '${p.revenue.maturityMonth}');
    put('workingDays', '${p.revenue.workingDaysMonth}');
    put('unitLabel', p.revenue.unitLabel);

    _season = [
      for (var i = 0; i < 12; i++)
        TextEditingController(text: plainNum(p.revenue.seasonality[i])),
    ];

    put('ownEquity', plainNum(p.financing.ownEquity));
    put('loanPrincipal', plainNum(p.financing.loanPrincipal));
    put('loanRate', pc(p.financing.annualRate));
    put('loanTerm', '${p.financing.termMonths}');
    put('loanGrace', '${p.financing.graceMonths}');
    put('softPrincipal', plainNum(p.financing.softLoanPrincipal));
    put('softRate', pc(p.financing.softLoanAnnualRate));
    put('softTerm', '${p.financing.softLoanTermMonths}');
    put('softGrace', '${p.financing.softLoanGraceMonths}');
    put('subsidy', pc(p.financing.bankRateSubsidyPct));
    _dayCount = p.financing.dayCount;

    _regime = p.tax.regime;
    _ifuEligible = p.tax.ifuEligible;
    _vatRegistered = p.tax.vatRegistered;
    _amountsAre = p.tax.amountsAre;
    _casnosInOpex = p.tax.casnosInOpex;
    _exemptionKeepsMinimum = p.tax.exemptionKeepsMinimum;
    put('activityKind', p.tax.activityKind);
    put('ifuRate', pc(p.tax.ifuRate));
    put('ifuCeiling', plainNum(p.tax.ifuCeiling));
    put('ifuMinimum', plainNum(p.tax.ifuMinimumAnnual));
    put('ibsRate', pc(p.tax.ibsRate));
    put('ibsMinimum', plainNum(p.tax.ibsMinimumAnnual));
    put('vatRate', pc(p.tax.vatRate));
    put('cnas', pc(p.tax.cnasEmployerPct));
    put('casnos', plainNum(p.tax.casnosAnnual));
    put('exemptionMonths', '${p.tax.taxExemptionMonths}');

    // إعادة تهيئة حقول النصوص من المستند الأصلي (نصّ حرفي) حين توفّر —
    // كي تبقى بصمة SHA-256 مطابقة لبصمة المحرّك المرجعي قبل أي تعديل.
    if (widget.sourceInputs != null) {
      for (final field in kSourceFields) {
        if (field.kind == FieldKind.flag) continue;
        final controller = _controllerFor(field.key);
        if (controller == null) continue;
        final literal = literalAt(widget.sourceInputs!, field.path);
        if (literal == null) continue;
        // حقول النسبة تُعرض كنسبة مئوية (×100) بينما تُخزن في المستند ككسر.
        controller.text = field.kind == FieldKind.percent
            ? fractionToPercentLiteral(literal)
            : literal;
      }
    }
    for (final entry in _allControllers()) {
      _seeded[entry.key] = entry.value.text;
    }
  }

  TextEditingController? _controllerFor(String key) {
    if (key.startsWith('season_')) {
      final i = int.tryParse(key.substring('season_'.length));
      if (i != null && i >= 0 && i < 12) return _season[i];
      return null;
    }
    return _c[key];
  }

  Iterable<MapEntry<String, TextEditingController>> _allControllers() sync* {
    yield* _c.entries;
    for (var i = 0; i < 12; i++) {
      yield MapEntry('season_$i', _season[i]);
    }
  }

  Map<String, dynamic> _buildStates() => <String, dynamic>{
        'regime': _regime,
        'amountsAre': _amountsAre,
        'dayCount': _dayCount,
        'vatRegistered': _vatRegistered,
        'ifuEligible': _ifuEligible,
        'casnosInOpex': _casnosInOpex,
        'exemptionKeepsMinimum': _exemptionKeepsMinimum,
      };

  Map<String, dynamic> _sourceDoc(FinancialInputs inputs) {
    final current = <String, String>{
      for (final e in _allControllers()) e.key: e.value.text,
    };
    return buildSourceInputs(
      template: widget.sourceInputs ?? inputs.toJson(),
      seeded: _seeded,
      current: current,
      states: _buildStates(),
    );
  }

  Decimal _d(String key) => tryParseNumber(_c[key]!.text) ?? Decimal.zero;

  int _i(String key) => _d(key).toBigInt().toInt();

  Decimal _pct(String key) => _d(key).shift(-2);

  /// تحقق صارم قبل القراءة: نص غير رقمي أو قيمة سالبة في حقل لا يقبلها
  /// خطأٌ صريح للمستخدم — بدل تحويله صامتاً إلى صفر (خطر نزاهة صامت).
  /// الاستثناء الوحيد المسموح بالسالب: «نمو شهري» (انكماش طلب مشروع).
  void _validateTexts() {
    String labelOf(String key) {
      if (key.startsWith('season_')) {
        final i = int.tryParse(key.substring('season_'.length));
        return 'الموسمية (الشهر ${(i ?? 0) + 1})';
      }
      return _labels[key] ?? key;
    }

    for (final entry in _allControllers()) {
      final key = entry.key;
      if (key == 'unitLabel' || key == 'activityKind') continue;
      final err = numericFieldError(
        key: key,
        label: labelOf(key),
        text: entry.value.text,
      );
      if (err != null) throw ArgumentError(err);
    }
  }

  FinancialInputs _read() {
    _validateTexts();
    var horizon = _i('horizon');
    if (horizon < 1) horizon = 1;
    if (horizon > 600) horizon = 600;
    var maturity = _i('maturity');
    if (maturity < 1) maturity = 1;
    if (maturity > 600) maturity = 600;
    var ramp = _i('ramp');
    if (ramp < 0) ramp = 0;
    if (ramp > horizon) ramp = horizon;
    final season = <Decimal>[
      for (var i = 0; i < 12; i++)
        tryParseNumber(_season[i].text) ?? Decimal.one,
    ];
    final label = _c['unitLabel']!.text.trim();
    final activity = _c['activityKind']!.text.trim();

    var regime = _regime;
    if (!_ifuEligible && regime == 'ifu') regime = 'ibs';

    return FinancialInputs(
      horizonMonths: horizon,
      rampUpMonths: ramp,
      discountRateAnnual: _pct('discount'),
      ownerDrawMonth: _d('ownerDraw'),
      capex: Capex(
        equipment: _d('equipment'),
        fitOut: _d('fitOut'),
        vehicles: _d('vehicles'),
        permits: _d('permits'),
        depositMonths: _i('depositMonths'),
        contingencyPct: _pct('contingency'),
        equipmentLifeYears: _i('eqLife'),
        fitOutLifeYears: _i('fitLife'),
        vehiclesLifeYears: _i('vehLife'),
      ),
      workingCapital: WorkingCapital(
        initialStock: _d('initialStock'),
        receivableDays: _i('receivableDays'),
        payableDays: _i('payableDays'),
        cashBufferMonths: _i('cashBuffer'),
      ),
      opexFixed: OpexFixed(
        rentMonth: _d('rent'),
        salariesMonth: _d('salaries'),
        utilitiesMonth: _d('utilities'),
        insuranceYear: _d('insurance'),
        adminMonth: _d('admin'),
        otherMonth: _d('other'),
      ),
      opexVariable: OpexVariable(
        unitCost: _d('unitCost'),
        packagingUnit: _d('packaging'),
        deliveryUnit: _d('delivery'),
        commissionPct: _pct('commission'),
      ),
      revenue: Revenue(
        pricePerUnit: _d('price'),
        unitsMonth1: _d('units'),
        growthPctMonth: _pct('growth'),
        maturityMonth: maturity,
        seasonality: season,
        unitLabel: label.isEmpty ? 'وحدة' : label,
        workingDaysMonth: _i('workingDays'),
      ),
      financing: Financing(
        ownEquity: _d('ownEquity'),
        loanPrincipal: _d('loanPrincipal'),
        annualRate: _pct('loanRate'),
        termMonths: _i('loanTerm'),
        graceMonths: _i('loanGrace'),
        dayCount: _dayCount,
        softLoanPrincipal: _d('softPrincipal'),
        softLoanAnnualRate: _pct('softRate'),
        softLoanTermMonths: _i('softTerm'),
        softLoanGraceMonths: _i('softGrace'),
        bankRateSubsidyPct: _pct('subsidy'),
      ),
      tax: TaxRegime(
        regime: regime,
        activityKind: activity.isEmpty ? 'goods_trade' : activity,
        ifuEligible: _ifuEligible,
        ifuRate: _pct('ifuRate'),
        ifuCeiling: _d('ifuCeiling'),
        ifuMinimumAnnual: _d('ifuMinimum'),
        ibsRate: _pct('ibsRate'),
        ibsMinimumAnnual: _d('ibsMinimum'),
        vatRate: _pct('vatRate'),
        vatRegistered: _vatRegistered,
        amountsAre: _amountsAre,
        cnasEmployerPct: _pct('cnas'),
        casnosAnnual: _d('casnos'),
        casnosInOpex: _casnosInOpex,
        taxExemptionMonths: _i('exemptionMonths'),
        exemptionKeepsMinimum: _exemptionKeepsMinimum,
      ),
    );
  }

  Future<void> _compute() async {
    FocusScope.of(context).unfocus();
    try {
      final inputs = _read();
      final outputs = compute(inputs);
      final doc = _sourceDoc(inputs);
      final hash = inputsHash(doc);
      final pro = await Entitlement.isPro();
      if (widget.persist) {
        // حد المجاني: 3 مشاريع محفوظة. التحديث على مشروع قائم دائماً مسموح،
        // والحساب نفسه لا يتوقف أبداً — يُحجب الحفظ فقط مع رسالة واضحة.
        final existing = await ProjectStore.list();
        final isNew = !existing.any((e) => e.name == widget.projectName);
        if (pro || !isNew || existing.length < 3) {
          // احفظ المستند الحرفي نفسه — التطبيع عبر toJson كان يغيّر البصمة
          // بعد إعادة التحميل (اكتشفته رحلة الاستمرارية في الرقابة).
          await ProjectStore.saveRaw(widget.projectName, doc);
        } else {
          _snack('وصلت حد المشاريع المجانية (3 مشاريع محفوظة). '
              'احذف مشروعاً قديماً أو رقِّ إلى Pro لحفظ غير محدود — '
              'النتيجة التالية محسوبة كاملة رغم ذلك.');
        }
      }
      if (!mounted) return;
      // «ماذا لو» طبقة واجهة خالصة: فشلها لا يمنع عرض النتائج الأساسية.
      // للمجاني لا تُحسب أصلاً (تظهر بطاقة قفل في النتائج).
      List<ScenarioView>? scenarios;
      List<SensitivityView>? sensitivity;
      if (pro) {
        try {
          scenarios = computeScenarios(inputs, outputs);
          sensitivity = computeSensitivity(inputs, outputs.npv);
        } catch (_) {
          scenarios = null;
          sensitivity = null;
        }
      }
      await Navigator.of(context).push(MaterialPageRoute(
        builder: (_) => ResultsScreen(
          inputs: inputs,
          outputs: outputs,
          projectName: widget.projectName,
          inputsHash: hash,
          scenarios: scenarios,
          sensitivity: sensitivity,
          isPro: pro,
        ),
      ));
    } on ArgumentError catch (e) {
      _snack(e.message.toString());
    } catch (e) {
      _snack('تعذّر الحساب: $e');
    }
  }

  void _snack(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
  }

  void _showFieldHelp(String label, String detail) {
    showDialog<void>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(label),
        content: Text(detail,
            style: const TextStyle(fontSize: 13.5, height: 1.6)),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(),
            child: const Text('فهمت'),
          ),
        ],
      ),
    );
  }

  Widget _num(String key, String label,
      {String? suffix, String? hint, bool isInt = false}) {
    _labels[key] = label;
    final help = _fieldHelp[key];
    return Padding(
      padding: const EdgeInsets.only(top: 10),
      child: TextField(
        controller: _c[key],
        textDirection: TextDirection.ltr,
        keyboardType: TextInputType.numberWithOptions(decimal: !isInt),
        decoration: InputDecoration(
          labelText: label,
          suffixText: suffix,
          hintText: hint,
          hintTextDirection: TextDirection.rtl,
          helperText: help?.$1,
          suffixIcon: help == null
              ? null
              : IconButton(
                  icon: const Icon(Icons.help_outline, size: 19),
                  tooltip: 'شرح الحقل: $label',
                  onPressed: () => _showFieldHelp(label, help.$2),
                ),
        ),
      ),
    );
  }

  Widget _pair(Widget a, Widget b) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Expanded(child: a),
        const SizedBox(width: 10),
        Expanded(child: b),
      ],
    );
  }

  Widget _switch(String title, bool value, ValueChanged<bool> onChanged,
      {String? subtitle}) {
    return SwitchListTile(
      contentPadding: EdgeInsets.zero,
      value: value,
      onChanged: onChanged,
      title: Text(title, style: const TextStyle(fontSize: 14)),
      subtitle: subtitle == null
          ? null
          : Text(subtitle, style: const TextStyle(fontSize: 11.5)),
    );
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Scaffold(
      appBar: AppBar(
        title: Text(widget.projectName,
            style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 18)),
      ),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(16, 8, 16, 110),
        children: [
          const InfoBanner(
            text: 'كل المبالغ بالدينار الجزائري (دج). النسب تُكتب كرقم مئوي: '
                '26 تعني 26%. الكسور بالنقطة: 12.50. '
                'اترك الحقل صفراً إن لم ينطبق.',
            icon: Icons.straighten,
          ),
          SectionCard(
            title: 'المشروع والأفق',
            initiallyExpanded: true,
            children: [
              _pair(
                _num('horizon', 'أفق الدراسة (شهر)', isInt: true),
                _num('ramp', 'شهر بداية تدريجية (ramp-up)', isInt: true),
              ),
              _pair(
                _num('discount', 'معدّل الخصم السنوي', suffix: '%'),
                _num('ownerDraw', 'سحب المالك الشهري', suffix: 'دج'),
              ),
            ],
          ),
          SectionCard(
            title: 'رأس المال الابتدائي',
            subtitle: 'المعدّات والتجهيز قبل الانطلاق',
            children: [
              _pair(
                _num('equipment', 'معدّات', suffix: 'دج'),
                _num('fitOut', 'تهيئة المحل', suffix: 'دج'),
              ),
              _pair(
                _num('vehicles', 'وسائل نقل', suffix: 'دج'),
                _num('permits', 'تراخيص ورسوم', suffix: 'دج'),
              ),
              _pair(
                _num('depositMonths', 'ضمان إيجار (أشهر)', isInt: true),
                _num('contingency', 'احتياطي طوارئ', suffix: '%'),
              ),
              _pair(
                _num('eqLife', 'عمر المعدّات (سنة)', isInt: true),
                _num('fitLife', 'عمر التهيئة (سنة)', isInt: true),
              ),
              _pair(
                _num('vehLife', 'عمر النقل (سنة)', isInt: true),
                const SizedBox.shrink(),
              ),
            ],
          ),
          SectionCard(
            title: 'الإيراد والوحدات',
            children: [
              _pair(
                _num('price', 'سعر الوحدة', suffix: 'دج'),
                _num('units', 'وحدات الشهر الأول', isInt: true),
              ),
              _pair(
                _num('growth', 'نمو شهري', suffix: '%'),
                _num('maturity', 'شهر استقرار الطلب', isInt: true),
              ),
              _pair(
                _num('workingDays', 'أيام العمل/شهر', isInt: true),
                Padding(
                  padding: const EdgeInsets.only(top: 10),
                  child: TextField(
                    controller: _c['unitLabel'],
                    decoration: InputDecoration(
                      labelText: 'اسم الوحدة',
                      helperText: _fieldHelp['unitLabel']?.$1,
                      suffixIcon: IconButton(
                        icon: const Icon(Icons.help_outline, size: 19),
                        tooltip: 'شرح الحقل: اسم الوحدة',
                        onPressed: () => _showFieldHelp(
                            'اسم الوحدة', _fieldHelp['unitLabel']!.$2),
                      ),
                    ),
                  ),
                ),
              ),
              const SizedBox(height: 8),
              Text('الموسمية (1.0 = شهر عادي) — ${_fieldHelp['seasonality']?.$1 ?? ''}',
                  style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600)),
              const SizedBox(height: 2),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  for (var i = 0; i < 12; i++)
                    SizedBox(
                      width: 72,
                      child: TextField(
                        controller: _season[i],
                        textDirection: TextDirection.ltr,
                        keyboardType: const TextInputType.numberWithOptions(
                            decimal: true),
                        decoration: InputDecoration(
                          labelText: 'ش${i + 1}',
                          isDense: true,
                          contentPadding: const EdgeInsets.symmetric(
                              horizontal: 8, vertical: 10),
                        ),
                      ),
                    ),
                ],
              ),
            ],
          ),
          SectionCard(
            title: 'مصاريف ثابتة شهرية',
            subtitle: 'إيجار، رواتب، فواتير…',
            children: [
              _pair(
                _num('rent', 'إيجار', suffix: 'دج'),
                _num('salaries', 'رواتب إجمالية', suffix: 'دج'),
              ),
              _pair(
                _num('utilities', 'كهرباء وماء', suffix: 'دج'),
                _num('insurance', 'تأمين سنوي', suffix: 'دج'),
              ),
              _pair(
                _num('admin', 'مصاريف إدارية', suffix: 'دج'),
                _num('other', 'مصاريف أخرى', suffix: 'دج'),
              ),
            ],
          ),
          SectionCard(
            title: 'مصاريف متغيرة',
            subtitle: 'تُدفع مع كل وحدة مباعة',
            children: [
              _pair(
                _num('unitCost', 'تكلفة السلعة/الوحدة', suffix: 'دج'),
                _num('packaging', 'تغليف/وحدة', suffix: 'دج'),
              ),
              _pair(
                _num('delivery', 'توصيل/وحدة', suffix: 'دج'),
                _num('commission', 'عمولة على الإيراد', suffix: '%'),
              ),
            ],
          ),
          SectionCard(
            title: 'رأس المال العامل',
            children: [
              _pair(
                _num('initialStock', 'مخزون أولي', suffix: 'دج'),
                _num('cashBuffer', 'شهور سيولة احتياطية', isInt: true),
              ),
              _pair(
                _num('receivableDays', 'أيام التحصيل', isInt: true),
                _num('payableDays', 'أيام السداد للمورد', isInt: true),
              ),
              const SizedBox(height: 6),
              Text(
                'ملاحظة صريحة: «أيام التحصيل/السداد» و«أيام العمل/شهر» تُسجَّل '
                'للتقرير لكنها لا تدخل الحساب في هذا الإصدار (نفس سلوك المحرّك '
                'المرجعي v2). رأس المال العامل المحسوب = المخزون الأولي + '
                '(شهور السيولة × المصاريف الشهرية).',
                style: TextStyle(
                  fontSize: 11.5,
                  height: 1.55,
                  color: Theme.of(context).colorScheme.onSurfaceVariant,
                ),
              ),
            ],
          ),
          SectionCard(
            title: 'التمويل',
            subtitle: 'قرض بنكي أو قرض ميسّر (تحدث التغييرات في شروط السداد)',
            children: [
              _pair(
                _num('ownEquity', 'رأس مال المالك', suffix: 'دج'),
                _num('loanPrincipal', 'القرض البنكي', suffix: 'دج'),
              ),
              _pair(
                _num('loanRate', 'فائدة القرض', suffix: '%'),
                _num('subsidy', 'دعم الفائدة', suffix: '%'),
              ),
              _pair(
                _num('loanTerm', 'مدة القرض (شهر)', isInt: true),
                _num('loanGrace', 'إمهال القرض (شهر)', isInt: true),
              ),
              _pair(
                _num('softPrincipal', 'قرض ميسّر', suffix: 'دج'),
                _num('softRate', 'فائدته', suffix: '%'),
              ),
              _pair(
                _num('softTerm', 'مدته (شهر)', isInt: true),
                _num('softGrace', 'إمهاله (شهر)', isInt: true),
              ),
              const SizedBox(height: 10),
              DropdownButtonFormField<String>(
                initialValue: _dayCount,
                decoration: const InputDecoration(
                  labelText: 'أساس حساب الفائدة',
                  helperText: 'ACT/365 هو الأكثر شيوعاً في الجزائر',
                ),
                items: const [
                  DropdownMenuItem(value: 'ACT/365', child: Text('ACT/365')),
                  DropdownMenuItem(value: 'ACT/360', child: Text('ACT/360')),
                  DropdownMenuItem(value: '30E/360', child: Text('30E/360')),
                ],
                onChanged: (v) => setState(() => _dayCount = v ?? 'ACT/365'),
              ),
            ],
          ),
          SectionCard(
            title: 'الضرائب والاشتراكات',
            subtitle: 'النظام الجزائري: IFU أو النظام الحقيقي (IBS)',
            children: [
              SegmentedButton<String>(
                segments: const [
                  ButtonSegment(value: 'ifu', label: Text('IFU')),
                  ButtonSegment(value: 'ibs', label: Text('IBS')),
                  ButtonSegment(value: 'exempt', label: Text('معفى')),
                ],
                selected: {_regime},
                onSelectionChanged: (s) {
                  final next = s.first;
                  if (next == 'ifu' && !_ifuEligible) {
                    _snack('هذا النشاط مستثنى من IFU قانوناً — اختر IBS.');
                    return;
                  }
                  setState(() => _regime = next);
                },
              ),
              _switch(
                'النشاط مؤهّل لـ IFU',
                _ifuEligible,
                (v) => setState(() {
                  _ifuEligible = v;
                  if (!v && _regime == 'ifu') _regime = 'ibs';
                }),
                subtitle: 'بعض الأنشطة مستثناة قانوناً (Art. 282ter CIDTA)',
              ),
              _pair(
                _num('ifuRate', 'معدّل IFU', suffix: '%'),
                _num('ifuCeiling', 'سقف IFU السنوي', suffix: 'دج'),
              ),
              _pair(
                _num('ifuMinimum', 'حد أدنى IFU سنوي', suffix: 'دج'),
                _num('ibsRate', 'معدّل IBS', suffix: '%'),
              ),
              _pair(
                _num('ibsMinimum', 'حد أدنى IBS سنوي', suffix: 'دج'),
                _num('vatRate', 'معدّل TVA', suffix: '%'),
              ),
              _switch(
                'مسجّل في TVA',
                _vatRegistered,
                (v) => setState(() => _vatRegistered = v),
                subtitle: 'إلزامي قانوناً مع النظام الحقيقي (IBS)',
              ),
              const SizedBox(height: 6),
              DropdownButtonFormField<String>(
                initialValue: _amountsAre,
                decoration: const InputDecoration(
                  labelText: 'هل الأسعار المُدخلة تشمل TVA؟',
                  helperText: 'اختر «نعم — TTC» إن كانت أسعارك المعلنة شاملة الضريبة',
                ),
                items: const [
                  DropdownMenuItem(value: 'TTC', child: Text('نعم — TTC')),
                  DropdownMenuItem(value: 'HT', child: Text('لا — HT')),
                ],
                onChanged: (v) => setState(() => _amountsAre = v ?? 'TTC'),
              ),
              _pair(
                _num('cnas', 'اشتراك CNAS على المشغّل', suffix: '%'),
                _num('casnos', 'CASNOS سنوي', suffix: 'دج'),
              ),
              _switch(
                'CASNOS داخل المصاريف',
                _casnosInOpex,
                (v) => setState(() => _casnosInOpex = v),
                subtitle: 'يبقى الاشتراك مستحقاً حتى لو خسر المشروع',
              ),
              _pair(
                _num('exemptionMonths', 'أشهر الإعفاء الضريبي', isInt: true),
                const SizedBox.shrink(),
              ),
              _switch(
                'الحد الأدنى يبقى مستحقاً أثناء الإعفاء',
                _exemptionKeepsMinimum,
                (v) => setState(() => _exemptionKeepsMinimum = v),
                subtitle: 'حتى في أشهر الإعفاء قد تدفع الحد الأدنى الضريبي',
              ),
            ],
          ),
          const SizedBox(height: 10),
          Text(
            'بصمة المدخلات تُحسب عند العرض في النتائج؛ أي تغيير في رقم يغيّرها.',
            style: TextStyle(fontSize: 11.5, color: scheme.onSurfaceVariant),
          ),
        ],
      ),
      bottomNavigationBar: SafeArea(
        child: Padding(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 12),
          child: FilledButton.icon(
            onPressed: _compute,
            icon: const Icon(Icons.insights),
            label: const Text('احسب النتائج'),
          ),
        ),
      ),
    );
  }
}
