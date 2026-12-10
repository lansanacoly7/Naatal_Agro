import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../../ui/ui.dart';
import '../../../map/data/parcels.dart';

/// Accès bien visible à « Mes champs sur la carte » : les photos des cultures, une carte, un seul toucher.
class MyFieldsBanner extends ConsumerWidget {
  const MyFieldsBanner({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final parcels = ref.watch(parcelsProvider);
    if (parcels.isEmpty) return const SizedBox.shrink();
    final shown = parcels.take(3).toList();
    final c = context.c;

    return Padding(
      padding: const EdgeInsets.only(bottom: 28),
      child: PressScale(
        onTap: () {
          ref.read(showMyFieldsProvider.notifier).state = true;
          context.go('/markets');
        },
        semanticLabel: 'Voir mes champs sur la carte',
        child: Container(
          padding: const EdgeInsets.all(16),
          decoration: BoxDecoration(color: c.surface, borderRadius: BorderRadius.circular(24), border: Border.all(color: c.accent, width: 2)),
          child: Row(
            children: [
              SizedBox(
                width: 52 + (shown.length - 1) * 28,
                height: 52,
                child: Stack(
                  children: [
                    for (var i = 0; i < shown.length; i++)
                      Positioned(
                        left: i * 28,
                        child: Container(
                          width: 52,
                          height: 52,
                          padding: const EdgeInsets.all(2),
                          decoration: BoxDecoration(color: c.surface, shape: BoxShape.circle),
                          child: ClipOval(child: ProductPhoto(names: [shown[i].crop.cropType, shown[i].crop.name])),
                        ),
                      ),
                  ],
                ),
              ),
              const SizedBox(width: 12),
              Expanded(child: Text('Mes champs', style: TextStyle(fontSize: 19, fontWeight: FontWeight.w900, color: c.ink))),
              Icon(Icons.map_rounded, size: 34, color: c.accent),
              Icon(Icons.chevron_right_rounded, size: 28, color: c.ink2),
            ],
          ),
        ),
      ),
    );
  }
}
