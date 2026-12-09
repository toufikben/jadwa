import 'package:flutter/material.dart';

import '../../data/entitlement.dart';
import '../../data/presets.dart';
import '../../data/project_store.dart';
import '../../engine/models.dart';
import '../pro_paywall.dart';
import '../theme.dart';
import 'inputs_screen.dart';
import 'methodology_screen.dart';

class _HomeData {
  final List<Preset> presets;
  final List<SavedProject> projects;
  final bool isPro;

  const _HomeData(this.presets, this.projects, {this.isPro = false});
}

class HomeScreen extends StatefulWidget {
  /// حقن اختياري للاختبارات: عند تمريره لا يُلمَس أي أصل ولا تخزين.
  final List<Preset>? presets;
  final ({String name, FinancialInputs inputs, Map<String, dynamic> rawInputs})?
      last;

  const HomeScreen({super.key, this.presets, this.last});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  late Future<_HomeData> _future;
  bool _isPro = false;

  bool get _injected => widget.presets != null;

  @override
  void initState() {
    super.initState();
    _future = _load();
    _trackPro(_future);
  }

  void _trackPro(Future<_HomeData> f) {
    f.then((d) {
      if (mounted && d.isPro != _isPro) {
        setState(() {
          _isPro = d.isPro;
        });
      }
    });
  }

  Future<_HomeData> _load() async {
    if (widget.presets != null) {
      final last = widget.last;
      return _HomeData(widget.presets!, [
        if (last != null)
          SavedProject(
              id: last.name,
              name: last.name,
              doc: last.rawInputs,
              updatedAt: 0),
      ]);
    }
    final presets = await loadPresets();
    final projects = await ProjectStore.list();
    final pro = await Entitlement.isPro();
    return _HomeData(presets, projects, isPro: pro);
  }

  FinancialInputs? _entryInputs(SavedProject e) {
    try {
      return FinancialInputs.fromJson(e.doc);
    } catch (_) {
      return null;
    }
  }

  String _fmtDate(int ms) {
    if (ms <= 0) return '—';
    final d = DateTime.fromMillisecondsSinceEpoch(ms);
    String two(int v) => v.toString().padLeft(2, '0');
    return '${d.year}/${two(d.month)}/${two(d.day)}';
  }

  void _reload() {
    if (!mounted) return;
    final fresh = _load();
    _trackPro(fresh);
    setState(() {
      _future = fresh;
    });
  }

  Future<void> _confirmDelete(SavedProject e) async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('حذف المشروع؟'),
        content: Text('سيُحذف «${e.name}» نهائياً من هذا الجهاز.'),
        actions: [
          TextButton(
              onPressed: () => Navigator.of(ctx).pop(false),
              child: const Text('إلغاء')),
          FilledButton(
              onPressed: () => Navigator.of(ctx).pop(true),
              child: const Text('حذف')),
        ],
      ),
    );
    if (ok == true) {
      await ProjectStore.delete(e.id);
      _reload();
    }
  }

  Future<void> _renameProject(SavedProject e) async {
    final controller = TextEditingController(text: e.name);
    final newName = await showDialog<String>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('إعادة تسمية المشروع'),
        content: TextField(
          controller: controller,
          autofocus: true,
          decoration: const InputDecoration(labelText: 'الاسم الجديد'),
        ),
        actions: [
          TextButton(
              onPressed: () => Navigator.of(ctx).pop(),
              child: const Text('إلغاء')),
          FilledButton(
              onPressed: () =>
                  Navigator.of(ctx).pop(controller.text.trim()),
              child: const Text('حفظ')),
        ],
      ),
    );
    controller.dispose();
    if (newName == null || newName.isEmpty || newName == e.name) return;
    await ProjectStore.rename(e.id, newName);
    _reload();
  }

  void _openInputs(FinancialInputs inputs, String name,
      {Map<String, dynamic>? sourceInputs}) {
    Navigator.of(context)
        .push(MaterialPageRoute(
          builder: (_) => InputsScreen(
            initial: inputs,
            projectName: name,
            persist: !_injected,
            sourceInputs: sourceInputs,
          ),
        ))
        // الحفظ يحدث عند الحساب داخل شاشة الإدخال — عند الرجوع أعد التحميل
        // ليظهر زر «متابعة آخر مشروع» فوراً (وإلا بقيت البيانات القديمة).
        .then((_) {
      if (!mounted) return;
      final fresh = _load();
      setState(() {
        _future = fresh;
      });
    });
  }

  void _openMethodology() {
    Navigator.of(context).push(
        MaterialPageRoute(builder: (_) => const MethodologyScreen()));
  }

  IconData _iconFor(String key) {
    switch (key) {
      case 'bakery':
        return Icons.bakery_dining_outlined;
      case 'cafe':
        return Icons.local_cafe_outlined;
      case 'print':
        return Icons.print_outlined;
      default:
        return Icons.storefront_outlined;
    }
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Scaffold(
      appBar: AppBar(
        title: const Text('جدوى',
            style: TextStyle(fontWeight: FontWeight.w800, fontSize: 22)),
        actions: [
          if (_isPro)
            const Padding(
              padding: EdgeInsets.only(left: 4, right: 2),
              child: Chip(
                avatar: Icon(Icons.star, size: 16),
                label: Text('Pro'),
                visualDensity: VisualDensity.compact,
              ),
            )
          else
            TextButton(
              onPressed: () => showProDialog(context),
              child: const Text('رقِّ إلى Pro'),
            ),
          IconButton(
            tooltip: 'المنهجية والحدود',
            onPressed: _openMethodology,
            icon: const Icon(Icons.menu_book_outlined),
          ),
        ],
      ),
      body: FutureBuilder<_HomeData>(
        future: _future,
        builder: (context, snapshot) {
          if (snapshot.connectionState != ConnectionState.done) {
            return const Center(child: CircularProgressIndicator());
          }
          final data = snapshot.data;
          if (data == null) {
            return Center(
              child: Text('تعذّر تحميل القوالب: ${snapshot.error}'),
            );
          }
          final lastEntry =
              data.projects.isEmpty ? null : data.projects.first;
          final lastInputs =
              lastEntry == null ? null : _entryInputs(lastEntry);
          return ListView(
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 28),
            children: [
              _Hero(scheme: scheme),
              const SizedBox(height: 16),
              if (lastEntry != null && lastInputs != null) ...[
                FilledButton.tonalIcon(
                  onPressed: () => _openInputs(
                      lastInputs, lastEntry.name,
                      sourceInputs: lastEntry.doc),
                  icon: const Icon(Icons.history),
                  label: Text('متابعة آخر مشروع — ${lastEntry.name}'),
                  style: FilledButton.styleFrom(
                    minimumSize: const Size.fromHeight(48),
                  ),
                ),
                const SizedBox(height: 8),
              ],
              FilledButton.icon(
                onPressed: () => _openInputs(blankProject(), 'مشروعي'),
                icon: const Icon(Icons.add),
                label: const Text('ابدأ من الصفر'),
                style: FilledButton.styleFrom(
                  minimumSize: const Size.fromHeight(52),
                ),
              ),
              if (!_injected && data.projects.isNotEmpty) ...[
                const SizedBox(height: 20),
                Text('مشاريعي المحفوظة',
                    style: TextStyle(
                      fontSize: 14,
                      fontWeight: FontWeight.w700,
                      color: scheme.onSurfaceVariant,
                    )),
                const SizedBox(height: 6),
                for (final e in data.projects)
                  Card(
                    elevation: 0,
                    margin: const EdgeInsets.symmetric(vertical: 4),
                    clipBehavior: Clip.antiAlias,
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(16),
                      side: BorderSide(
                          color: scheme.outlineVariant.withValues(alpha: 0.7)),
                    ),
                    child: ListTile(
                      onTap: () {
                        final inp = _entryInputs(e);
                        if (inp == null) {
                          ScaffoldMessenger.of(context).showSnackBar(
                              const SnackBar(
                                  content:
                                      Text('تعذّر فتح المشروع المحفوظ.')));
                          return;
                        }
                        _openInputs(inp, e.name, sourceInputs: e.doc);
                      },
                      contentPadding: const EdgeInsets.symmetric(
                          horizontal: 14, vertical: 4),
                      leading: CircleAvatar(
                        backgroundColor: scheme.primaryContainer,
                        foregroundColor: scheme.onPrimaryContainer,
                        child: const Icon(Icons.folder_open_outlined),
                      ),
                      title: Text(e.name,
                          style: const TextStyle(fontWeight: FontWeight.w700)),
                      subtitle: Text('آخر تعديل: ${_fmtDate(e.updatedAt)}',
                          style: const TextStyle(fontSize: 12)),
                      trailing: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          IconButton(
                            tooltip: 'إعادة تسمية',
                            icon: const Icon(Icons.edit_outlined, size: 20),
                            onPressed: () => _renameProject(e),
                          ),
                          IconButton(
                            tooltip: 'حذف',
                            icon: const Icon(Icons.delete_outline, size: 20),
                            onPressed: () => _confirmDelete(e),
                          ),
                        ],
                      ),
                    ),
                  ),
              ],
              const SizedBox(height: 20),
              Text('أو جرّب مثالاً جاهزاً',
                  style: TextStyle(
                    fontSize: 14,
                    fontWeight: FontWeight.w700,
                    color: scheme.onSurfaceVariant,
                  )),
              const SizedBox(height: 4),
              Text(
                'أمثلة افتراضية محسوبة مسبقاً للاستكشاف فقط — ليست بيانات سوق، '
                'وكل رقم فيها قابل للتعديل.',
                style: TextStyle(fontSize: 12, color: scheme.onSurfaceVariant),
              ),
              const SizedBox(height: 10),
              for (final preset in data.presets)
                Card(
                  elevation: 0,
                  margin: const EdgeInsets.symmetric(vertical: 4),
                  clipBehavior: Clip.antiAlias,
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(16),
                    side: BorderSide(
                        color: scheme.outlineVariant.withValues(alpha: 0.7)),
                  ),
                  child: ListTile(
                    onTap: () => _openInputs(preset.inputs, preset.title,
                        sourceInputs: preset.rawInputs),
                    contentPadding:
                        const EdgeInsets.symmetric(horizontal: 14, vertical: 4),
                    leading: CircleAvatar(
                      backgroundColor: scheme.primaryContainer,
                      foregroundColor: scheme.onPrimaryContainer,
                      child: Icon(_iconFor(preset.key)),
                    ),
                    title: Text(preset.title,
                        style: const TextStyle(fontWeight: FontWeight.w700)),
                    subtitle: Padding(
                      padding: const EdgeInsets.only(top: 2),
                      child: Text(preset.description,
                          style: const TextStyle(fontSize: 12)),
                    ),
                    trailing: const Icon(Icons.chevron_left),
                  ),
                ),
              const SizedBox(height: 20),
              Container(
                padding: const EdgeInsets.all(14),
                decoration: BoxDecoration(
                  color: scheme.surfaceContainerHighest.withValues(alpha: 0.55),
                  borderRadius: BorderRadius.circular(14),
                ),
                child: Text(
                  'جدوى أداة تقدير حتمية: تحسب ما تُدخله أنت، وتُظهر تحذيرات بنيوية '
                  'حين تكون الأرقام متناقضة. لا تجلب أسعار سوق ولا تفترض طلباً — '
                  'لأنها ليست نصيحة مالية أو ضريبية.',
                  style: TextStyle(
                      fontSize: 12, height: 1.6, color: scheme.onSurfaceVariant),
                ),
              ),
            ],
          );
        },
      ),
    );
  }
}

class _Hero extends StatelessWidget {
  final ColorScheme scheme;

  const _Hero({required this.scheme});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(20),
        gradient: LinearGradient(
          begin: Alignment.topRight,
          end: Alignment.bottomLeft,
          colors: [
            kJadwaSeed,
            Color.lerp(kJadwaSeed, Colors.black, 0.25) ?? kJadwaSeed,
          ],
        ),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Icon(Icons.calculate_outlined, color: Colors.white, size: 26),
              const SizedBox(width: 8),
              Text(
                'قرار مشروعك، بأرقامك',
                style: TextStyle(
                    color: Colors.white.withValues(alpha: 0.95),
                    fontSize: 16,
                    fontWeight: FontWeight.w700),
              ),
            ],
          ),
          const SizedBox(height: 8),
          Text(
            'قدّر جدوى مشروعك الصغير في الجزائر: استرداد، تدفق نقدي، ضريبة، '
            'وتمويل — دون إنترنت ودون إنشاء حساب.',
            style: TextStyle(
              color: Colors.white.withValues(alpha: 0.88),
              fontSize: 13,
              height: 1.6,
            ),
          ),
          const SizedBox(height: 10),
          Row(
            children: [
              _Chip(text: 'حتمي 100%'),
              SizedBox(width: 8),
              _Chip(text: 'بلا إنترنت'),
              SizedBox(width: 8),
              _Chip(text: 'بلا حساب'),
            ],
          ),
        ],
      ),
    );
  }
}

class _Chip extends StatelessWidget {
  final String text;

  const _Chip({required this.text});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: 0.16),
        borderRadius: BorderRadius.circular(20),
      ),
      child: Text(text,
          style: const TextStyle(
              color: Colors.white, fontSize: 11, fontWeight: FontWeight.w600)),
    );
  }
}
