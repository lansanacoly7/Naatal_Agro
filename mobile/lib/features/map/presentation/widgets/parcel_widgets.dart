import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../../screens/markets/market_page_data.dart' show MarketRoute;
import '../../../../screens/markets/market_route_page.dart';
import '../../../../screens/markets/markets_data.dart' show userLocationProvider;
import '../../../../ui/ui.dart';
import '../../../agriculture/data/models/crop.dart';
import '../../../auth/data/auth_provider.dart';
import '../../data/parcels.dart';

const _fieldGreen = Color(0xFF1B5E20);

/// La balise d'un champ : la photo de ce qui y pousse, la pointe sur l'endroit.
class ParcelPin extends StatelessWidget {
  const ParcelPin({super.key, required this.crop, this.selected = false});

  final Crop crop;
  final bool selected;

  static const size = 62.0;
  static const markerWidth = 78.0;
  static double get markerHeight => MapPin.heightFor(size) * 1.2;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      button: true,
      label: 'Champ de ${crop.cropType}',
      child: Align(
        alignment: Alignment.bottomCenter,
        child: MapPin(
          color: _fieldGreen,
          size: size,
          selected: selected,
          child: ClipOval(
            child: SizedBox(width: size - 10, height: size - 10, child: ProductPhoto(names: [crop.cropType, crop.name])),
          ),
        ),
      ),
    );
  }
}

/// Tout sur un champ : photo, surface, récolte, dernier travail, lieu, et le chemin pour y aller.
class ParcelCard extends ConsumerStatefulWidget {
  const ParcelCard({super.key, required this.parcel, required this.onClose});

  final Parcel parcel;
  final VoidCallback onClose;

  @override
  ConsumerState<ParcelCard> createState() => _ParcelCardState();
}

class _ParcelCardState extends ConsumerState<ParcelCard> {
  bool _busy = false;

  void _say(String message) => ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(message)));

  Future<void> _goThere() async {
    setState(() => _busy = true);
    try {
      var origin = ref.read(userLocationProvider).position;
      if (origin == null) {
        await ref.read(userLocationProvider.notifier).locate();
        if (!mounted) return;
        origin = ref.read(userLocationProvider).position;
      }
      if (origin == null) {
        _say('Activez la position du téléphone pour voir le chemin.');
        return;
      }
      final start = origin;
      final crop = widget.parcel.crop;
      final to = widget.parcel.position;
      final response = await ref.read(apiClientProvider).get(
        '/agriculture/crops/${crop.id}/route/',
        queryParams: {'lat': start.latitude, 'lon': start.longitude, 'to_lat': to.latitude, 'to_lon': to.longitude},
      );
      final route = MarketRoute.fromJson(Map<String, dynamic>.from(response.data as Map));
      if (!mounted) return;
      await Navigator.of(context).push(
        MaterialPageRoute<void>(
          builder: (_) => MarketRoutePage(
            title: 'Champ de ${crop.cropType}',
            destinationPin: ParcelPin(crop: crop),
            route: route,
            origin: start,
          ),
        ),
      );
    } catch (_) {
      if (mounted) _say('Chemin indisponible. Vérifiez la connexion.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final crop = widget.parcel.crop;
    final days = crop.daysToHarvest;
    final harvested = crop.status == 'harvested';
    final planted = crop.parsedPlantingDate;
    final done = [...crop.activities]..sort((a, b) => b.date.compareTo(a.date));
    final last = done.isEmpty ? null : done.first;
    final lastDay = last == null ? null : DateTime.tryParse(last.date);

    final String harvestText;
    if (harvested) {
      harvestText = 'Déjà récolté';
    } else if (days == null) {
      harvestText = 'Date de récolte inconnue';
    } else if (days <= 0) {
      harvestText = 'Prêt à récolter';
    } else {
      harvestText = 'Récolte dans $days jour${days > 1 ? 's' : ''}';
    }

    return Material(
      color: c.surface,
      elevation: 10,
      borderRadius: BorderRadius.circular(28),
      child: ConstrainedBox(
        constraints: BoxConstraints(maxHeight: MediaQuery.sizeOf(context).height * 0.52),
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(16),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Row(
                children: [
                  ClipRRect(
                    borderRadius: BorderRadius.circular(18),
                    child: SizedBox(width: 72, height: 72, child: ProductPhoto(names: [crop.cropType, crop.name])),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(crop.cropType, style: TextStyle(fontSize: 22, fontWeight: FontWeight.w900, color: c.ink)),
                        Text(
                          crop.name,
                          style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: c.ink2),
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                        ),
                      ],
                    ),
                  ),
                  IconButton(tooltip: 'Fermer', onPressed: widget.onClose, icon: const Icon(Icons.close_rounded, size: 28)),
                ],
              ),
              const SizedBox(height: 12),
              // « Y aller » reste visible sans faire défiler
              SizedBox(
                height: 58,
                child: FilledButton.icon(
                  onPressed: _busy ? null : _goThere,
                  style: FilledButton.styleFrom(
                    backgroundColor: c.accent,
                    foregroundColor: c.onAccent,
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(18)),
                  ),
                  icon: _busy
                      ? const SizedBox(width: 22, height: 22, child: CircularProgressIndicator(strokeWidth: 2.5))
                      : const Icon(Icons.directions_rounded, size: 30),
                  label: const Text('Y aller', style: TextStyle(fontSize: 20, fontWeight: FontWeight.w900)),
                ),
              ),
              const SizedBox(height: 12),
              _Fact(icon: Icons.agriculture_rounded, text: harvestText, strong: true),
              if (!harvested && crop.progressOrNull != null) ...[
                const SizedBox(height: 4),
                ClipRRect(
                  borderRadius: BorderRadius.circular(8),
                  child: LinearProgressIndicator(value: crop.progressOrNull, minHeight: 10, backgroundColor: c.line, color: c.accent),
                ),
                const SizedBox(height: 4),
              ],
              _Fact(icon: Icons.square_foot_rounded, text: '${Fmt.decimal(crop.areaSize)} hectare${crop.areaSize >= 2 ? 's' : ''}'),
              if (planted != null) _Fact(icon: Icons.grass_rounded, text: 'Semé le ${Fmt.dayMonth(planted)}'),
              if (last != null)
                _Fact(
                  icon: Icons.history_rounded,
                  text: 'Dernier travail : ${last.activityType}${lastDay == null ? '' : ', ${Fmt.dayMonth(lastDay)}'}',
                ),
              // Le lieu est celui donné à la création du champ ; sur la carte, la balise le montre à peu près
              _Fact(icon: Icons.place_rounded, text: crop.location.isEmpty ? 'Lieu non précisé' : crop.location),
              const SizedBox(height: 8),
              TextButton.icon(
                onPressed: () => context.push('/crop_detail', extra: crop),
                icon: const Icon(Icons.visibility_rounded),
                label: const Text('Voir ma culture', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700)),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _Fact extends StatelessWidget {
  const _Fact({required this.icon, required this.text, this.strong = false});

  final IconData icon;
  final String text;
  final bool strong;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(
        children: [
          Icon(icon, size: strong ? 28 : 22, color: context.c.accent),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              text,
              style: TextStyle(fontSize: strong ? 19 : 15, fontWeight: strong ? FontWeight.w900 : FontWeight.w600, color: context.c.ink),
            ),
          ),
        ],
      ),
    );
  }
}

/// Sans champ choisi : les champs en photos, en bas de la carte.
class ParcelStrip extends StatelessWidget {
  const ParcelStrip({super.key, required this.parcels, required this.onPick});

  final List<Parcel> parcels;
  final ValueChanged<Parcel> onPick;

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    if (parcels.isEmpty) {
      return Material(
        color: c.surface,
        elevation: 8,
        borderRadius: BorderRadius.circular(24),
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text("Vous n'avez pas encore de champ.", style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700, color: c.ink)),
              const SizedBox(height: 10),
              PillButton(label: 'Ajouter un champ', icon: Icons.add_rounded, expand: true, onPressed: () => context.go('/agriculture')),
            ],
          ),
        ),
      );
    }
    return SizedBox(
      height: 132,
      child: ListView.separated(
        scrollDirection: Axis.horizontal,
        itemCount: parcels.length,
        separatorBuilder: (_, __) => const SizedBox(width: 10),
        itemBuilder: (context, i) {
          final crop = parcels[i].crop;
          return PressScale(
            onTap: () => onPick(parcels[i]),
            semanticLabel: 'Champ de ${crop.cropType}',
            child: Material(
              color: c.surface,
              elevation: 6,
              borderRadius: BorderRadius.circular(22),
              child: SizedBox(
                width: 112,
                child: Padding(
                  padding: const EdgeInsets.all(8),
                  child: Column(
                    children: [
                      Expanded(
                        child: ClipRRect(
                          borderRadius: BorderRadius.circular(16),
                          child: ProductPhoto(names: [crop.cropType, crop.name]),
                        ),
                      ),
                      const SizedBox(height: 6),
                      Text(
                        crop.cropType,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: TextStyle(fontSize: 15, fontWeight: FontWeight.w800, color: c.ink),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          );
        },
      ),
    );
  }
}
