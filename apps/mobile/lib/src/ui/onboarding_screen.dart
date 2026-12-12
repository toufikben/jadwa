import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'screens/home_screen.dart';

/// مفتاح تفضيل «أُكملت صفحات الشرح الأولى».
const String kOnboardedKey = 'jadwa.onboarded.v1';

/// بوابة أول تشغيل: تعرض صفحات الشرح مرة واحدة فقط (حتى الإكمال أو التخطي)،
/// ثم الرئيسية مباشرة في التشغيلات التالية. أي فشل تخزين ⇒ الرئيسية بأمان
/// (لا حصر للمستخدم في صفحات لا تُغلق أبداً).
class OnboardingGate extends StatefulWidget {
  const OnboardingGate({super.key});

  @override
  State<OnboardingGate> createState() => _OnboardingGateState();
}

class _OnboardingGateState extends State<OnboardingGate> {
  bool? _onboarded; // null = ما زال التحميل

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    bool seen;
    try {
      seen =
          (await SharedPreferences.getInstance()).getBool(kOnboardedKey) ??
              false;
    } catch (_) {
      seen = true; // فشل التخزين ⇒ لا نحصر المستخدم، يدخل الرئيسية.
    }
    if (mounted) setState(() => _onboarded = seen);
  }

  Future<void> _finish() async {
    try {
      await (await SharedPreferences.getInstance())
          .setBool(kOnboardedKey, true);
    } catch (_) {
      // حتى لو فشل الحفظ، نكمل للرئيسية في هذه الجلسة.
    }
    if (mounted) setState(() => _onboarded = true);
  }

  @override
  Widget build(BuildContext context) {
    final seen = _onboarded;
    if (seen == null) {
      return const Scaffold(
        body: Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text('جدوى',
                  style: TextStyle(fontSize: 40, fontWeight: FontWeight.w800)),
              SizedBox(height: 16),
              CircularProgressIndicator(),
            ],
          ),
        ),
      );
    }
    if (seen) return const HomeScreen();
    return OnboardingScreen(onDone: _finish);
  }
}

class _Page {
  final IconData icon;
  final String title;
  final String body;
  const _Page(this.icon, this.title, this.body);
}

const List<_Page> _pages = [
  _Page(
    Icons.calculate,
    'قدّر جدوى مشروعك',
    'أدخل أرقام مشروعك الصغير — الاستثمار والتكاليف والمبيعات — '
        'فيحسبها «جدوى» فوراً على جهازك: بلا إنترنت، بلا حساب مستخدم، '
        'وبلا أي بيانات سوق مختلقة.',
  ),
  _Page(
    Icons.assessment,
    'نتائج مالية حقيقية',
    'صافي القيمة الحالية NPV ومعدل العائد الداخلي IRR وفترة الاسترداد '
        'ونقطة التعادل، بضرائب جزائرية فعلية: IFU وTVA واشتراكات CNAS '
        'وCASNOS — وبمحرك حتمي دقيق لا يقرّب في الوسط أبداً.',
  ),
  _Page(
    Icons.workspace_premium,
    'تحذيرات ذكية… وPro اختياري',
    'ينبّهك التطبيق عند تناقض أرقامك — فجوة تمويل أو عجز نقدي مبكر — '
        'والحساب الأساسي مجاني للأبد؛ Pro يفتح تصدير PDF الرسمي '
        'والسيناريوهات وجدول سداد القروض.',
  ),
];

/// صفحات شرح قصيرة قبل أول استعمال: ماذا يفعل التطبيق وكيف يعمل.
class OnboardingScreen extends StatefulWidget {
  final VoidCallback onDone;

  const OnboardingScreen({super.key, required this.onDone});

  @override
  State<OnboardingScreen> createState() => _OnboardingScreenState();
}

class _OnboardingScreenState extends State<OnboardingScreen> {
  final _controller = PageController();
  int _index = 0;

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  bool get _isLast => _index == _pages.length - 1;

  void _next() {
    if (_isLast) {
      widget.onDone();
    } else {
      _controller.nextPage(
        duration: const Duration(milliseconds: 300),
        curve: Curves.easeInOut,
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Scaffold(
      appBar: AppBar(
        actions: [
          TextButton(
            onPressed: widget.onDone,
            child: const Text('تخطي'),
          ),
        ],
      ),
      body: SafeArea(
        child: Column(
          children: [
            Expanded(
              child: PageView.builder(
                controller: _controller,
                itemCount: _pages.length,
                onPageChanged: (i) => setState(() => _index = i),
                itemBuilder: (context, i) {
                  final page = _pages[i];
                  return Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 28),
                    child: Column(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        CircleAvatar(
                          radius: 56,
                          backgroundColor: scheme.primaryContainer,
                          child: Icon(page.icon,
                              size: 56, color: scheme.onPrimaryContainer),
                        ),
                        const SizedBox(height: 28),
                        Text(
                          page.title,
                          textAlign: TextAlign.center,
                          style: const TextStyle(
                              fontSize: 26, fontWeight: FontWeight.w800),
                        ),
                        const SizedBox(height: 14),
                        Text(
                          page.body,
                          textAlign: TextAlign.center,
                          style: const TextStyle(fontSize: 16, height: 1.7),
                        ),
                      ],
                    ),
                  );
                },
              ),
            ),
            Row(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                for (var i = 0; i < _pages.length; i++)
                  AnimatedContainer(
                    duration: const Duration(milliseconds: 200),
                    margin: const EdgeInsets.symmetric(horizontal: 4),
                    width: i == _index ? 22 : 9,
                    height: 9,
                    decoration: BoxDecoration(
                      color: i == _index
                          ? scheme.primary
                          : scheme.outlineVariant,
                      borderRadius: BorderRadius.circular(5),
                    ),
                  ),
              ],
            ),
            const SizedBox(height: 20),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 28),
              child: SizedBox(
                width: double.infinity,
                child: FilledButton(
                  onPressed: _next,
                  child: Text(_isLast ? 'ابدأ الآن' : 'التالي'),
                ),
              ),
            ),
            const SizedBox(height: 28),
          ],
        ),
      ),
    );
  }
}
