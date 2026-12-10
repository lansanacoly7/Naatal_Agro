import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../ui/ui.dart';

/// Gros boutons d'appel sous une réponse d'urgence : un seul appui, sans recopier de numéro.
/// Seuls les numéros que le serveur a écrits dans sa réponse sont proposés.
class EmergencyCalls extends StatelessWidget {
  const EmergencyCalls({super.key, required this.text});

  final String text;

  /// (nom affiché, numéro composé, motif qui doit figurer dans la réponse)
  static final _numbers = <(String, String, RegExp)>[
    ('SAMU', '1515', RegExp(r'\b1515\b')),
    ('Centre antipoison', '338254007', RegExp(r'33 825 40 07')),
    ('Pompiers', '18', RegExp(r'Pompiers\W+18\b', caseSensitive: false)),
  ];

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final found = _numbers.where((n) => n.$3.hasMatch(text)).toList();
    if (found.isEmpty) return const SizedBox.shrink();
    return Padding(
      padding: const EdgeInsets.only(bottom: Space.m),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          for (final (name, number, _) in found)
            Padding(
              padding: const EdgeInsets.only(bottom: Space.s),
              child: Semantics(
                button: true,
                label: 'Appeler $name',
                child: PressScale(
                  onTap: () async {
                    final messenger = ScaffoldMessenger.of(context);
                    if (!await launchUrl(Uri(scheme: 'tel', path: number))) {
                      messenger.showSnackBar(SnackBar(content: Text('Composez le $number sur votre téléphone.')));
                    }
                  },
                  child: Container(
                    constraints: const BoxConstraints(minHeight: 68),
                    padding: const EdgeInsets.symmetric(horizontal: Space.l, vertical: Space.s),
                    decoration: BoxDecoration(color: c.clay, borderRadius: BorderRadius.circular(Radii.l)),
                    child: Row(
                      children: [
                        Icon(Icons.call_rounded, color: c.onAccent, size: 34),
                        const SizedBox(width: Space.m),
                        Expanded(
                          child: Text(name, style: T.title(color: c.onAccent).copyWith(fontSize: 21, fontWeight: FontWeight.w800)),
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            ),
        ],
      ),
    );
  }
}
