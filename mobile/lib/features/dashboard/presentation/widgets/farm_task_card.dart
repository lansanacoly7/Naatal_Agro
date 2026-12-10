import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/network/api_client.dart';
import '../../../../ui/ui.dart';
import '../../../auth/data/auth_provider.dart';
import '../../data/models/dashboard_data.dart';

/// Ce que la personne vient de cocher, avant même le retour du serveur. Partagé entre les sections de
/// l'accueil : une tâche cochée à un endroit est « faite » partout.
final taskDoneProvider = StateProvider<Map<String, bool>>((ref) => const {});

/// Une tâche des champs, lisible sans lire : une grosse image du travail, un gros bouton « C'est fait ».
/// Une fois cochée, toute la carte devient verte avec une grande coche.
class FarmTaskCard extends ConsumerWidget {
  const FarmTaskCard({super.key, required this.event});

  final CalendarEvent event;

  Future<void> _setDone(BuildContext context, WidgetRef ref, bool done) async {
    final overrides = ref.read(taskDoneProvider.notifier);
    final messenger = ScaffoldMessenger.of(context);
    final ApiClient api = ref.read(apiClientProvider);
    overrides.state = {...overrides.state, event.id: done};
    HapticFeedback.mediumImpact();
    try {
      await api.patch(
        '/agriculture/activities/${event.id}/',
        data: {'done_at': done ? DateTime.now().toUtc().toIso8601String() : null},
      );
    } catch (_) {
      overrides.state = {...overrides.state, event.id: !done};
      messenger.showSnackBar(const SnackBar(content: Text('Pas enregistré. Réessayez.')));
    }
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final done = ref.watch(taskDoneProvider)[event.id] ?? event.isCompleted;
    final look = _lookOf(event.title);
    final ink = done ? context.c.onAccent : context.c.ink;
    final soft = done ? context.c.onAccent.withValues(alpha: 0.85) : context.c.ink2;
    final title = event.title.isEmpty ? 'Travail' : event.title[0].toUpperCase() + event.title.substring(1);

    return Semantics(
      container: true,
      label: done ? '$title, fait' : '$title, à faire',
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 250),
        curve: Curves.easeOut,
        width: double.infinity,
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(
          color: done ? context.c.accent : context.c.surface,
          borderRadius: BorderRadius.circular(24),
          border: Border.all(color: done ? context.c.accent : context.c.line),
        ),
        child: Column(
          children: [
            Row(
              children: [
                AnimatedSwitcher(
                  duration: const Duration(milliseconds: 350),
                  switchInCurve: Curves.easeOutBack,
                  transitionBuilder: (child, animation) => ScaleTransition(scale: animation, child: child),
                  child: Container(
                    key: ValueKey(done),
                    width: 64,
                    height: 64,
                    decoration: BoxDecoration(
                      color: done ? context.c.onAccent : look.color.withValues(alpha: 0.16),
                      shape: BoxShape.circle,
                    ),
                    child: Icon(done ? Icons.check_rounded : look.icon, size: done ? 44 : 34, color: done ? context.c.accent : look.color),
                  ),
                ),
                const SizedBox(width: 14),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(title, style: TextStyle(fontSize: 20, fontWeight: FontWeight.w800, color: ink)),
                      const SizedBox(height: 4),
                      Text(
                        [if (event.phase.isNotEmpty) event.phase, _when(event)].join(' · '),
                        style: TextStyle(fontSize: 15, fontWeight: FontWeight.w600, color: soft),
                        maxLines: 2,
                        overflow: TextOverflow.ellipsis,
                      ),
                    ],
                  ),
                ),
              ],
            ),
            if (event.id.isNotEmpty) ...[
              const SizedBox(height: 14),
              if (done)
                Row(
                  children: [
                    Expanded(
                      child: Text("C'est fait !", style: TextStyle(fontSize: 22, fontWeight: FontWeight.w900, color: ink)),
                    ),
                    TextButton.icon(
                      onPressed: () => _setDone(context, ref, false),
                      style: TextButton.styleFrom(foregroundColor: ink, minimumSize: const Size(48, 48)),
                      icon: const Icon(Icons.undo_rounded),
                      label: const Text('Annuler'),
                    ),
                  ],
                )
              else
                SizedBox(
                  width: double.infinity,
                  height: 56,
                  child: FilledButton.icon(
                    onPressed: () => _setDone(context, ref, true),
                    style: FilledButton.styleFrom(
                      backgroundColor: context.c.accent,
                      foregroundColor: context.c.onAccent,
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(18)),
                    ),
                    icon: const Icon(Icons.check_rounded, size: 28),
                    label: const Text("C'est fait", style: TextStyle(fontSize: 19, fontWeight: FontWeight.w800)),
                  ),
                ),
            ],
          ],
        ),
      ),
    );
  }

  static String _when(CalendarEvent event) {
    final day = DateTime.tryParse(event.day);
    if (day == null) return event.date.replaceAll('\n', ' ').trim();
    final now = DateTime.now();
    final days = DateTime.utc(day.year, day.month, day.day).difference(DateTime.utc(now.year, now.month, now.day)).inDays;
    if (days <= 0) return "aujourd'hui";
    if (days == 1) return 'demain';
    return 'dans $days jours';
  }

  static ({IconData icon, Color color}) _lookOf(String activity) {
    final a = activity.toLowerCase();
    if (a.contains('irrig') || a.contains('arros') || a.contains('water')) return (icon: Icons.water_drop_rounded, color: Colors.blueAccent);
    if (a.contains('semis') || a.contains('plant')) return (icon: Icons.grass_rounded, color: Colors.green);
    if (a.contains('récolte') || a.contains('recolte')) return (icon: Icons.agriculture_rounded, color: Colors.amber.shade800);
    if (a.contains('trait') || a.contains('fert') || a.contains('engrais')) return (icon: Icons.science_rounded, color: Colors.purple);
    return (icon: Icons.eco_rounded, color: Colors.green);
  }
}
