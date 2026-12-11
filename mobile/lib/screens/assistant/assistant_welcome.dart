import 'package:flutter/material.dart';

import '../../ui/ui.dart';

/// Accueil de Naatal IA pensé pour quelqu'un qui lit peu : un gros bouton pour parler, puis des tuiles avec une icône
/// et deux mots. Chaque tuile envoie la phrase que l'assistant comprend.
class AssistantWelcome extends StatelessWidget {
  const AssistantWelcome({
    super.key,
    required this.name,
    required this.onAsk,
    required this.onPhoto,
    required this.onReport,
    required this.onMic,
  });

  final String name;
  final ValueChanged<String> onAsk;
  final VoidCallback onPhoto;
  final VoidCallback onReport;
  final VoidCallback onMic;

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final tiles = <_TileData>[
      _TileData('Dépense', Icons.payments_rounded, const Color(0xFFD9480F), () => onAsk('Enregistre une dépense')),
      _TileData('Travail fait', Icons.water_drop_rounded, const Color(0xFF1971C2), () => onAsk('Ajoute une activité')),
      _TileData('Vente', Icons.storefront_rounded, const Color(0xFF2B8A3E), () => onAsk("J'ai fait une vente")),
      _TileData('Mes récoltes', Icons.agriculture_rounded, const Color(0xFFB08900), () => onAsk('Quand est-ce que je récolte mes cultures ?')),
      _TileData('Mon argent', Icons.account_balance_wallet_rounded, const Color(0xFF0B7285), () => onAsk('Quel est mon solde ?')),
      _TileData('Plante malade', Icons.photo_camera_rounded, const Color(0xFF9C36B5), onPhoto),
    ];

    return ListView(
      padding: const EdgeInsets.fromLTRB(Space.gutter, Space.l, Space.gutter, 220),
      children: [
        Text(
          name.isEmpty ? 'Bonjour !' : 'Bonjour $name !',
          textAlign: TextAlign.center,
          style: T.largeTitle(color: c.ink),
        ),
        const SizedBox(height: Space.l),
        Center(
          child: PressScale(
            onTap: onMic,
            semanticLabel: 'Parler à Naatal IA',
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Container(
                  width: 104,
                  height: 104,
                  decoration: BoxDecoration(
                    color: c.accent,
                    shape: BoxShape.circle,
                    boxShadow: [BoxShadow(color: c.accent.withValues(alpha: 0.35), blurRadius: 24, offset: const Offset(0, 8))],
                  ),
                  child: Icon(Icons.mic_rounded, size: 56, color: c.onAccent),
                ),
                const SizedBox(height: Space.s),
                Text('Parler', style: T.title(color: c.ink)),
              ],
            ),
          ),
        ),
        const SizedBox(height: Space.xl),
        for (var i = 0; i < tiles.length; i += 2)
          Padding(
            padding: const EdgeInsets.only(bottom: Space.m),
            child: Row(
              children: [
                Expanded(child: _Tile(tiles[i])),
                const SizedBox(width: Space.m),
                Expanded(child: _Tile(tiles[i + 1])),
              ],
            ),
          ),
        const SizedBox(height: Space.s),
        PillButton(
          label: 'Signaler une maladie',
          icon: Icons.warning_amber_rounded,
          variant: PillVariant.danger,
          expand: true,
          onPressed: onReport,
        ),
      ],
    );
  }
}

class _TileData {
  const _TileData(this.label, this.icon, this.color, this.onTap);

  final String label;
  final IconData icon;
  final Color color;
  final VoidCallback onTap;
}

class _Tile extends StatelessWidget {
  const _Tile(this.data);

  final _TileData data;

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return PressScale(
      onTap: data.onTap,
      semanticLabel: data.label,
      child: Container(
        constraints: const BoxConstraints(minHeight: 124),
        padding: const EdgeInsets.symmetric(horizontal: Space.s, vertical: Space.l),
        decoration: BoxDecoration(
          color: c.surface,
          borderRadius: BorderRadius.circular(Radii.l),
          border: Border.all(color: c.line),
        ),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Container(
              width: 60,
              height: 60,
              decoration: BoxDecoration(color: data.color, shape: BoxShape.circle),
              child: Icon(data.icon, size: 32, color: Colors.white),
            ),
            const SizedBox(height: Space.s),
            Text(data.label, textAlign: TextAlign.center, style: T.body(color: c.ink, weight: 700).copyWith(fontSize: 17)),
          ],
        ),
      ),
    );
  }
}
