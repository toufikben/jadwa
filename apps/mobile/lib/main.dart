import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';

import 'src/data/billing.dart';
import 'src/ui/onboarding_screen.dart';
import 'src/ui/theme.dart';

void main() {
  ProBilling.listen();
  runApp(const JadwaApp());
}

class JadwaApp extends StatelessWidget {
  /// حقن اختياري للاختبارات.
  final Widget? home;

  const JadwaApp({super.key, this.home});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'جدوى',
      debugShowCheckedModeBanner: false,
      theme: buildTheme(),
      locale: const Locale('ar'),
      supportedLocales: const [Locale('ar')],
      localizationsDelegates: GlobalMaterialLocalizations.delegates,
      builder: (context, child) => Directionality(
        textDirection: TextDirection.rtl,
        child: child ?? const SizedBox.shrink(),
      ),
      home: home ?? const OnboardingGate(),
    );
  }
}
