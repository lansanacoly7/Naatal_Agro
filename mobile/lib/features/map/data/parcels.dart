import 'dart:math' as math;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:latlong2/latlong.dart';

import '../../agriculture/data/agriculture_provider.dart';
import '../../agriculture/data/models/crop.dart';
import '../../profile/data/profile_provider.dart';

/// Un champ et sa place sur la carte.
class Parcel {
  const Parcel({required this.crop, required this.position, required this.exact});

  final Crop crop;
  final LatLng position;

  /// Faux tant que la personne n'a pas montré où est son champ : on l'affiche alors près de sa localité.
  final bool exact;
}

/// Communes et villages agricoles, du plus précis au plus large.
const Map<String, LatLng> _localities = {
  'sebikotane': LatLng(14.7464, -17.1369),
  'diamniadio': LatLng(14.7236, -17.1840),
  'sangalkam': LatLng(14.7811, -17.2272),
  'bambilor': LatLng(14.7903, -17.1767),
  'bargny': LatLng(14.6967, -17.2306),
  'rufisque': LatLng(14.7167, -17.2667),
  'keur massar': LatLng(14.7833, -17.3167),
  'yeumbeul': LatLng(14.7747, -17.3544),
  'malika': LatLng(14.7940, -17.3370),
  'guediawaye': LatLng(14.7760, -17.3970),
  'pikine': LatLng(14.7550, -17.3900),
  'kayar': LatLng(14.9186, -17.1197),
  'pout': LatLng(14.7736, -17.0600),
  'mboro': LatLng(15.1360, -16.8930),
  'tivaouane': LatLng(14.9500, -16.8167),
  'mbour': LatLng(14.4220, -16.9640),
  'kebemer': LatLng(15.3730, -16.4470),
  'linguere': LatLng(15.3950, -15.1190),
  'richard toll': LatLng(16.4620, -15.7010),
  'dagana': LatLng(16.5170, -15.5050),
  'podor': LatLng(16.6520, -14.9590),
  'touba': LatLng(14.8625, -15.8756),
  'mbacke': LatLng(14.7900, -15.9080),
  'nioro': LatLng(13.7500, -15.7900),
  'bakel': LatLng(14.9050, -12.4570),
  'velingara': LatLng(13.1500, -14.1100),
  'bignona': LatLng(12.8100, -16.2260),
};

/// Chefs-lieux des régions. Pour Dakar, le point est dans la zone agricole de la région, pas au centre-ville.
const Map<String, LatLng> _regions = {
  'thies': LatLng(14.7910, -16.9260),
  'saint-louis': LatLng(16.0333, -16.4800),
  'saint louis': LatLng(16.0333, -16.4800),
  'kaolack': LatLng(14.1500, -16.0733),
  'diourbel': LatLng(14.6500, -16.2333),
  'fatick': LatLng(14.3390, -16.4110),
  'ziguinchor': LatLng(12.5700, -16.2600),
  'kolda': LatLng(12.8950, -14.9400),
  'tambacounda': LatLng(13.7700, -13.6670),
  'louga': LatLng(15.6180, -16.2240),
  'matam': LatLng(15.6559, -13.2554),
  'kedougou': LatLng(12.5564, -12.1747),
  'sedhiou': LatLng(12.7081, -15.5569),
  'kaffrine': LatLng(14.1059, -15.5508),
  'dakar': LatLng(14.7811, -17.2272),
};

String _plain(String text) => text
    .toLowerCase()
    .replaceAll(RegExp('[éèêë]'), 'e')
    .replaceAll(RegExp('[àâä]'), 'a')
    .replaceAll(RegExp('[îï]'), 'i')
    .replaceAll(RegExp('[ôö]'), 'o');

LatLng? _find(Map<String, LatLng> places, String text) {
  final plain = _plain(text);
  for (final entry in places.entries) {
    if (plain.contains(entry.key)) return entry.value;
  }
  return null;
}

/// Place les champs : à leur position enregistrée si on l'a, sinon près de la commune écrite sur le champ,
/// puis près de celle de la personne. Les champs d'un même lieu sont écartés pour ne pas se cacher.
List<Parcel> placeParcels(List<Crop> crops, String userLocation) {
  final used = <LatLng, int>{};
  final parcels = <Parcel>[];
  for (final crop in crops) {
    final lat = crop.latitude, lon = crop.longitude;
    if (lat != null && lon != null) {
      parcels.add(Parcel(crop: crop, position: LatLng(lat, lon), exact: true));
      continue;
    }
    final base = _find(_localities, crop.location) ??
        _find(_localities, userLocation) ??
        _find(_regions, crop.location) ??
        _find(_regions, userLocation);
    if (base == null) continue; // aucun lieu connu : mieux vaut ne pas l'inventer
    final k = used.update(base, (n) => n + 1, ifAbsent: () => 0);
    final radius = 0.012 * math.sqrt(k.toDouble());
    final angle = k * 2.39996; // angle d'or : les balises se répartissent autour du lieu
    parcels.add(Parcel(
      crop: crop,
      position: LatLng(base.latitude + radius * math.sin(angle), base.longitude + radius * math.cos(angle)),
      exact: false,
    ));
  }
  return parcels;
}

final parcelsProvider = Provider<List<Parcel>>((ref) {
  final crops = ref.watch(cropsProvider).valueOrNull ?? const <Crop>[];
  final location = ref.watch(profileNotifierProvider).valueOrNull?.location ?? '';
  return placeParcels(crops, location);
});

/// La carte des marchés montre-t-elle les champs de la personne à la place des marchés ?
final showMyFieldsProvider = StateProvider<bool>((ref) => false);
