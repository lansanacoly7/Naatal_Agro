import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../../../ui/appearance.dart';
import '../../../../ui/map_tiles.dart';
import 'package:latlong2/latlong.dart';

import '../../../../core/location/location_access.dart' show locationFixLabel;
import '../../../../core/location/senegal_regions.dart';
import '../../../../screens/markets/markets_data.dart' show userLocationProvider;
import '../../../../ui/senegal_map.dart';
import '../../../../ui/ui.dart';
import '../../../markets/data/models/market.dart';
import '../../../profile/data/profile_provider.dart';
import '../../data/map_provider.dart';
import '../../data/models/map_marker_item.dart';
import '../../data/parcels.dart';
import '../widgets/parcel_widgets.dart';

/// Écran Cartographique Interactif Naatal Agro
/// Visualisation géolocalisée des marchés agricoles et des parcelles de l'exploitant au Sénégal.
class MapScreen extends ConsumerStatefulWidget {
  const MapScreen({super.key, this.initialMarket});

  final Market? initialMarket;

  @override
  ConsumerState<MapScreen> createState() => _MapScreenState();
}

class _MapScreenState extends ConsumerState<MapScreen> {
  final MapController _mapController = MapController();
  final TextEditingController _searchController = TextEditingController();

  static const LatLng _senegalCenter = LatLng(14.4974, -14.4524);
  static const double _defaultZoom = 7.2;

  MapMarkerItem? _selectedItem;
  String _searchQuery = '';

  @override
  void initState() {
    super.initState();
    if (widget.initialMarket != null) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        final pos = widget.initialMarket!.latLng;
        if (pos != null) {
          _mapController.move(pos, 13.0);
          setState(() {
            _selectedItem = MapMarkerItem(
              id: 'market_${widget.initialMarket!.id}',
              title: widget.initialMarket!.name,
              subtitle: 'Marché · ${widget.initialMarket!.region}',
              position: pos,
              type: MapMarkerType.market,
              market: widget.initialMarket,
              detailText: 'Horaires : ${widget.initialMarket!.openingTime?.substring(0, 5) ?? "08:00"} - ${widget.initialMarket!.closingTime?.substring(0, 5) ?? "18:00"}',
            );
          });
        }
      });
    } else {
      // Dès l'ouverture, on cherche où se trouve la personne pour zoomer sur sa localité
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (!mounted) return;
        final location = ref.read(userLocationProvider);
        if (location.position != null && isInSenegal(location.position!)) {
          _mapController.move(location.position!, 12.5);
        } else if (!location.loading) {
          ref.read(userLocationProvider.notifier).locate();
        }
      });
    }
  }

  @override
  void dispose() {
    _searchController.dispose();
    _mapController.dispose();
    super.dispose();
  }

  /// Revient sur la personne, ou la cherche si on ne sait pas encore où elle est.
  void _goToMe(LatLng? me) {
    if (me == null) {
      final notifier = ref.read(userLocationProvider.notifier);
      ref.read(userLocationProvider).needsFix ? notifier.enable() : notifier.locate();
    } else {
      _mapController.move(me, 13.5);
    }
  }

  void _resetToSenegal() {
    _mapController.move(_senegalCenter, _defaultZoom);
    setState(() => _selectedItem = null);
  }

  MapOptions? _cachedOptions;
  String? _cachedOptionsKey;

  /// Les mêmes options tant que l'écran et la région ne changent pas : flutter_map refuse qu'on les remplace caméra en cours.
  MapOptions _optionsFor(double minZoom, SenegalRegion? region, BoxConstraints box) {
    final key = '${box.biggest.width.round()}x${box.biggest.height.round()}-${region?.name}';
    if (_cachedOptions != null && _cachedOptionsKey == key) return _cachedOptions!;
    _cachedOptionsKey = key;
    return _cachedOptions = MapOptions(
                // Ouverte sur la région de la personne si on la connaît, puis recadrée sur sa position
                initialCenter: region != null ? LatLng(region.lat, region.lon) : _senegalCenter,
                initialZoom: math.max(region != null ? 10 : _defaultZoom, minZoom),
                minZoom: minZoom,
                // La carte ne tourne jamais : on zoome et on se déplace, c'est tout
                interactionOptions: const InteractionOptions(flags: InteractiveFlag.all & ~InteractiveFlag.rotate),
                maxZoom: 18.0,
                cameraConstraint: senegalCameraConstraint,
                onTap: (_, __) {
                  if (_selectedItem != null) {
                    setState(() => _selectedItem = null);
                  }
                },
              );
  }

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final markersAsync = ref.watch(mapMarkersProvider);
    final activeFilter = ref.watch(mapFilterProvider);
    final location = ref.watch(userLocationProvider);
    final me = location.position != null && isInSenegal(location.position!) ? location.position : null;
    final initials = ref.watch(profileNotifierProvider).valueOrNull?.initials;
    final regionText = ref.watch(profileNotifierProvider).valueOrNull?.location;
    final region = regionText == null || regionText.trim().isEmpty ? null : SenegalRegions.fromName(regionText);

    // Quand la position arrive, la carte zoome sur la localité de la personne
    ref.listen(userLocationProvider, (previous, next) {
      final position = next.position;
      if (position != null && position != previous?.position && isInSenegal(position) && _selectedItem == null) {
        _mapController.move(position, 12.5);
      } else if (next.error != null && next.error != previous?.error && mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(
          content: Text(next.error!),
          action: next.needsFix
              ? SnackBarAction(label: locationFixLabel(next.access!), onPressed: () => ref.read(userLocationProvider.notifier).enable())
              : null,
        ));
      }
    });

    return Scaffold(
      backgroundColor: c.bg,
      appBar: AppBar(
        title: const Text('Carte interactive', style: TextStyle(fontWeight: FontWeight.w800)),
        backgroundColor: c.surface,
        foregroundColor: c.ink,
        elevation: 0,
        actions: [
          IconButton(
            tooltip: 'Vue globale Sénégal',
            icon: const Icon(Icons.public_rounded),
            onPressed: _resetToSenegal,
          ),
        ],
      ),
      body: Stack(
        children: [
          // 1. Fond de Carte OpenStreetMap
          Positioned.fill(
            child: LayoutBuilder(builder: (context, box) {
              // Dézoom limité : l'écran ne peut jamais montrer autre chose que le Sénégal
              final minZoom = senegalFitZoom(box.biggest);
              return LightOnly(child: FlutterMap(
              mapController: _mapController,
              options: _optionsFor(minZoom, region, box),
              children: [
                const NaatalTileLayer(),
                // Voile : rien n'est visible hors du Sénégal
                const SenegalMask(),
                // Layer des Marqueurs
                markersAsync.when(
                  data: (markers) {
                    final filtered = markers.where((m) {
                      if (_searchQuery.trim().isEmpty) return true;
                      final q = _searchQuery.toLowerCase();
                      return m.title.toLowerCase().contains(q) || m.subtitle.toLowerCase().contains(q);
                    }).toList();

                    return MarkerLayer(
                      markers: [
                        for (final item in filtered)
                          Marker(
                            point: item.position,
                            width: item.isCrop ? ParcelPin.markerWidth : 56,
                            height: item.isCrop ? ParcelPin.markerHeight : MapPin.heightFor(44) * 1.2,
                            alignment: Alignment.topCenter,
                            child: GestureDetector(
                              behavior: HitTestBehavior.opaque,
                              onTap: () {
                                setState(() => _selectedItem = item);
                                _mapController.move(item.position, 12.0);
                              },
                              child: item.isCrop
                                  ? ParcelPin(crop: item.crop!, selected: _selectedItem?.id == item.id)
                                  : Align(
                                      alignment: Alignment.bottomCenter,
                                      child: MapPin(
                                        color: const Color(0xFF1B5E20),
                                        size: 44,
                                        selected: _selectedItem?.id == item.id,
                                        child: const Icon(Icons.storefront_rounded, color: Colors.white, size: 22),
                                      ),
                                    ),
                            ),
                          ),
                        // Avatar de la personne, au-dessus des balises
                        if (me != null)
                          Marker(
                            point: me,
                            width: UserAvatarPin.markerWidth,
                            height: UserAvatarPin.markerHeight,
                            alignment: Alignment.topCenter,
                            child: UserAvatarPin(initials: initials),
                          ),
                      ],
                    );
                  },
                  // Pendant le chargement, on montre déjà la personne
                  loading: () => MarkerLayer(markers: [
                    if (me != null)
                      Marker(
                        point: me,
                        width: UserAvatarPin.markerWidth,
                        height: UserAvatarPin.markerHeight,
                        alignment: Alignment.topCenter,
                        child: UserAvatarPin(initials: initials),
                      ),
                  ]),
                  error: (_, __) => const SizedBox.shrink(),
                ),
                SimpleAttributionWidget(source: Text(NaatalTileLayer.attribution)),
              ],
              ));
            }),
          ),

          // 2. Barre de Recherche et Filtres Flottants
          Positioned(
            top: Space.m,
            left: Space.m,
            right: Space.m,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                // Champ de recherche
                Container(
                  decoration: BoxDecoration(
                    color: c.surface,
                    borderRadius: BorderRadius.circular(Radii.l),
                    boxShadow: [
                      BoxShadow(
                        color: Colors.black.withValues(alpha: 0.1),
                        blurRadius: 10,
                        offset: const Offset(0, 3),
                      ),
                    ],
                  ),
                  child: TextField(
                    controller: _searchController,
                    onChanged: (val) => setState(() => _searchQuery = val),
                    style: T.body(color: c.ink),
                    decoration: InputDecoration(
                      hintText: 'Rechercher un marché ou une parcelle…',
                      hintStyle: T.body(color: c.ink2),
                      prefixIcon: Icon(Icons.search_rounded, color: c.ink2),
                      suffixIcon: _searchQuery.isNotEmpty
                          ? IconButton(
                              icon: const Icon(Icons.clear_rounded),
                              onPressed: () {
                                _searchController.clear();
                                setState(() => _searchQuery = '');
                              },
                            )
                          : null,
                      border: InputBorder.none,
                      contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
                    ),
                  ),
                ),
                const SizedBox(height: Space.s),

                // Filtres Catégories
                SingleChildScrollView(
                  scrollDirection: Axis.horizontal,
                  child: Row(
                    children: [
                      _buildFilterChip('Tous', MapFilter.all, activeFilter),
                      const SizedBox(width: Space.s),
                      _buildFilterChip('Marchés du Sénégal', MapFilter.markets, activeFilter, icon: Icons.storefront_rounded),
                      const SizedBox(width: Space.s),
                      _buildFilterChip('Mes Parcelles', MapFilter.crops, activeFilter, icon: Icons.grass_rounded),
                    ],
                  ),
                ),
              ],
            ),
          ),

          // 3. Bouton Flottant de Géolocalisation
          Positioned(
            right: Space.m,
            bottom: _selectedItem != null ? 220 : Space.l,
            child: FloatingActionButton(
              heroTag: 'map_gps_btn',
              backgroundColor: c.surface,
              foregroundColor: c.accent,
              elevation: 4,
              onPressed: location.loading ? null : () => _goToMe(me),
              child: location.loading
                  ? const SizedBox(
                      width: 20,
                      height: 20,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : Icon(me == null ? Icons.my_location_outlined : Icons.my_location_rounded),
            ),
          ),

          // 4. Carte d'Information Modale lors de la Sélection d'un Marqueur
          if (_selectedItem != null)
            Positioned(
              left: Space.m,
              right: Space.m,
              bottom: Space.l,
              child: _selectedItem!.isCrop ? _parcelCard(_selectedItem!) : _buildItemCard(context, _selectedItem!),
            ),
        ],
      ),
    );
  }

  Widget _parcelCard(MapMarkerItem item) {
    for (final parcel in ref.watch(parcelsProvider)) {
      if (parcel.crop.id != item.crop?.id) continue;
      return ParcelCard(
        key: ValueKey(parcel.crop.id),
        parcel: parcel,
        onClose: () => setState(() => _selectedItem = null),
      );
    }
    return const SizedBox.shrink();
  }

  Widget _buildFilterChip(String label, MapFilter filter, MapFilter activeFilter, {IconData? icon}) {
    final c = context.c;
    final isSelected = filter == activeFilter;
    return GestureDetector(
      onTap: () => ref.read(mapFilterProvider.notifier).state = filter,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
        decoration: BoxDecoration(
          color: isSelected ? c.accent : c.surface,
          borderRadius: BorderRadius.circular(Radii.pill),
          boxShadow: [
            BoxShadow(
              color: Colors.black.withValues(alpha: 0.08),
              blurRadius: 6,
              offset: const Offset(0, 2),
            ),
          ],
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (icon != null) ...[
              Icon(icon, size: 16, color: isSelected ? c.onAccent : c.ink),
              const SizedBox(width: 6),
            ],
            Text(
              label,
              style: T.caption(
                color: isSelected ? c.onAccent : c.ink,
                weight: 700,
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildItemCard(BuildContext context, MapMarkerItem item) {
    final c = context.c;
    final isMarket = item.isMarket;
    final themeColor = isMarket ? const Color(0xFF1B5E20) : const Color(0xFFE65100);

    return Card(
      elevation: 8,
      shadowColor: Colors.black.withValues(alpha: 0.2),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(Radii.xl)),
      color: c.surface,
      child: Padding(
        padding: const EdgeInsets.all(Space.l),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                Container(
                  padding: const EdgeInsets.all(10),
                  decoration: BoxDecoration(
                    color: themeColor.withValues(alpha: 0.12),
                    shape: BoxShape.circle,
                  ),
                  child: Icon(
                    isMarket ? Icons.storefront_rounded : Icons.grass_rounded,
                    color: themeColor,
                    size: 24,
                  ),
                ),
                const SizedBox(width: Space.m),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(item.title, style: T.title(color: c.ink)),
                      Text(item.subtitle, style: T.caption(color: c.ink2, weight: 600)),
                    ],
                  ),
                ),
                IconButton(
                  icon: const Icon(Icons.close_rounded),
                  onPressed: () => setState(() => _selectedItem = null),
                ),
              ],
            ),
            if (item.detailText != null) ...[
              const SizedBox(height: Space.m),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                decoration: BoxDecoration(
                  color: c.surfaceAlt,
                  borderRadius: BorderRadius.circular(Radii.m),
                ),
                child: Text(item.detailText!, style: T.body(color: c.ink)),
              ),
            ],
            const SizedBox(height: Space.l),
            ElevatedButton.icon(
              onPressed: () {
                if (item.isMarket && item.market != null) {
                  context.push('/market-detail', extra: item.market);
                } else if (item.isCrop && item.crop != null) {
                  context.push('/crop_detail', extra: item.crop);
                }
              },
              icon: Icon(isMarket ? Icons.shopping_basket_outlined : Icons.visibility_outlined),
              label: Text(
                isMarket ? 'Consulter les cotations du marché' : 'Accéder à la parcelle',
                style: const TextStyle(fontWeight: FontWeight.bold),
              ),
              style: ElevatedButton.styleFrom(
                backgroundColor: themeColor,
                foregroundColor: Colors.white,
                padding: const EdgeInsets.symmetric(vertical: 14),
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(Radii.m)),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
