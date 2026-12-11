// Catalogue de tutoriels vidéo pratiques d'encadrement agricole sénégalais et sahélien.
// Permet aux agriculteurs peu alphabétisés ou préférant le support visuel
// d'accéder directement aux démonstrations pratiques en champ.

class GuideVideoInfo {
  final String title;
  final String channel;
  final String url;
  final String duration;
  final String description;

  const GuideVideoInfo({
    required this.title,
    required this.channel,
    required this.url,
    required this.duration,
    this.description = 'Tutoriel pratique d\'encadrement agricole au champ.',
  });
}

// Vide tant que chaque lien n'a pas été ouvert et vérifié par une personne : les liens
// précédents n'existaient pas sur YouTube (contrôle du 10/12/2026).
const Map<String, GuideVideoInfo> kCuratedCropVideos = {};

/// Retrouve le tutoriel vidéo pour un slug ou nom de culture donné.
GuideVideoInfo? findVideoForCrop(String? slugOrName) {
  if (slugOrName == null || slugOrName.trim().isEmpty) return null;
  final clean = slugOrName
      .toLowerCase()
      .replaceAll(RegExp(r'[^a-z0-9]'), '-')
      .replaceAll(RegExp(r'-+'), '-')
      .trim();

  // 1. Recherche directe par clé slug
  if (kCuratedCropVideos.containsKey(clean)) {
    return kCuratedCropVideos[clean];
  }

  // 2. Recherche partielle
  for (final entry in kCuratedCropVideos.entries) {
    if (clean.contains(entry.key) || entry.key.contains(clean)) {
      return entry.value;
    }
  }

  return null;
}
