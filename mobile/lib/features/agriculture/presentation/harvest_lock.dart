import 'package:flutter/material.dart';

import '../../../ui/ui.dart';
import '../data/models/crop.dart';

/// Une culture ne se récolte qu'à maturité : tant que la date prévue n'est pas arrivée, la récolte est refusée.
/// (Si la date n'est pas connue, on ne bloque pas : on ne devine pas.)
bool isHarvestLocked(Crop crop) {
  final harvested = crop.status.toLowerCase() == 'harvested' || crop.harvests.isNotEmpty;
  final days = crop.daysToHarvest;
  return !harvested && days != null && days > 0;
}

/// Avertissement quand on touche « Récolter » sur une culture qui n'est pas mûre.
Future<void> showHarvestLockedNotice(BuildContext context, Crop crop) {
  final days = crop.daysToHarvest ?? 0;
  final when = days == 1 ? 'demain' : 'dans $days jours';
  return showDialog<void>(
    context: context,
    builder: (ctx) {
      final c = ctx.c;
      return AlertDialog(
        backgroundColor: c.surface,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(Radii.l)),
        icon: Icon(Icons.lock_clock_rounded, size: 48, color: c.gold),
        title: Text('Pas encore mûre', textAlign: TextAlign.center, style: T.title(color: c.ink)),
        content: Text(
          '« ${crop.name} » n\'est pas prête à être récoltée.\nRécolte prévue $when.',
          textAlign: TextAlign.center,
          style: T.body(color: c.ink2),
        ),
        actionsAlignment: MainAxisAlignment.center,
        actions: [
          PillButton(label: 'J\'ai compris', expand: true, onPressed: () => Navigator.pop(ctx)),
        ],
      );
    },
  );
}
