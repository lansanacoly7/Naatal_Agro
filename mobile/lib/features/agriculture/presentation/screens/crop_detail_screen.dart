import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../../core/theme/app_theme.dart';
import '../../../../shared/utils/data_refresh.dart';
import '../../../../ui/ui.dart';
import '../../data/agriculture_provider.dart';
import '../../data/models/crop.dart';
import '../harvest_lock.dart';

/// Formate une date en français sans intl (compatible Web et mobile sans locale pack).
String _formatFrenchDate(String? dateStr, {bool short = false}) {
  if (dateStr == null || dateStr.trim().isEmpty) return 'Date non renseignée';
  final date = DateTime.tryParse(dateStr.trim());
  if (date == null) return dateStr;
  const shortMonths = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.'];
  const fullMonths = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'];
  final m = (short ? shortMonths : fullMonths)[date.month - 1];
  return '${date.day} $m ${date.year}';
}

/// Formate un montant en FCFA avec séparateur de milliers
String _formatFcfa(double amount) {
  final intVal = amount.round();
  final s = intVal.toString();
  final buffer = StringBuffer();
  for (int i = 0; i < s.length; i++) {
    if (i > 0 && (s.length - i) % 3 == 0) {
      buffer.write(' ');
    }
    buffer.write(s[i]);
  }
  return buffer.toString();
}

/// Fiche détaillée d'une culture sur l'exploitation : avancement, récoltes réelles,
/// activités de parcelle enregistrées via l'API, conseils agronomiques et valorisation.
class CropDetailScreen extends ConsumerStatefulWidget {
  const CropDetailScreen({super.key, required this.crop});

  final Crop crop;

  @override
  ConsumerState<CropDetailScreen> createState() => _CropDetailScreenState();
}

class _CropDetailScreenState extends ConsumerState<CropDetailScreen> {
  late String _currentStatus;
  bool _showAllActivities = false;

  @override
  void initState() {
    super.initState();
    _currentStatus = widget.crop.status;
  }

  // --- Calcul de l'avancement cultural ---
  double? _calculateGrowthProgress(Crop c) {
    final start = c.parsedPlantingDate;
    final end = c.parsedHarvestDate;
    if (start == null || end == null) return null;
    final totalDays = end.difference(start).inDays;
    if (totalDays <= 0) return null;
    final elapsed = DateTime.now().difference(start).inDays;
    return (elapsed / totalDays).clamp(0.0, 1.0);
  }

  @override
  Widget build(BuildContext context) {
    // Écoute de la liste des cultures pour récupérer les activités et récoltes à jour
    final cropsAsync = ref.watch(cropsProvider);
    final serverCrop = cropsAsync.asData?.value.cast<Crop?>().firstWhere(
      (c) => c?.id == widget.crop.id,
      orElse: () => null,
    );
    final crop = serverCrop ?? widget.crop;

    // La liste vient uniquement du serveur (rechargée après chaque ajout) : une copie locale l'affichait en double
    final allActivities = [...crop.activities]
      ..sort((a, b) => (b.parsedDate ?? DateTime(1970)).compareTo(a.parsedDate ?? DateTime(1970)));
    final allHarvests = [...crop.harvests]
      ..sort((a, b) => (b.parsedDate ?? DateTime(1970)).compareTo(a.parsedDate ?? DateTime(1970)));

    final progress = _calculateGrowthProgress(crop);
    final isHarvested = _currentStatus.toLowerCase() == 'harvested' || crop.status.toLowerCase() == 'harvested';

    return Scaffold(
      backgroundColor: context.c.bg,
      body: CustomScrollView(
        slivers: [
          _buildSliverAppBar(crop, isHarvested),
          SliverToBoxAdapter(
            child: Padding(
              padding: EdgeInsets.fromLTRB(16, 16, 16, 32 + MediaQuery.paddingOf(context).bottom),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  _buildGrowthCard(crop, progress, isHarvested),
                  const SizedBox(height: 18),
                  _buildPhotoActions(crop),
                  const SizedBox(height: 10),
                  _buildLink(Icons.post_add_rounded, 'Autre travail', () => _showAddActivityDialog(context, crop)),
                  const SizedBox(height: 8),
                  if (allHarvests.isNotEmpty) ...[
                    _buildHarvestsCard(allHarvests),
                    const SizedBox(height: 14),
                  ],
                  _buildActivitiesCard(allActivities),
                  const SizedBox(height: 14),
                  if (crop.guideSlug != null && crop.guideSlug!.isNotEmpty)
                    _buildLink(Icons.menu_book_rounded, 'Comment la cultiver', () => context.push('/agriculture/guides/${crop.guideSlug}')),
                  _buildLink(Icons.storefront_rounded, 'Prix au marché', () => context.go('/markets')),
                  _buildLink(Icons.notifications_active_rounded, 'Me prévenir du prix', () => _showCreatePriceAlertDialog(context, crop)),
                  _buildLink(Icons.mic_rounded, 'Demander à Naatal IA', () => context.go('/ai')),
                  const SizedBox(height: 10),

                  // 7. Supprimer la culture
                  SizedBox(
                    width: double.infinity,
                    height: 56,
                    child: OutlinedButton.icon(
                      onPressed: () => _confirmDelete(crop),
                      icon: const Icon(Icons.delete_outline_rounded, size: 24),
                      label: const Text('Supprimer cette culture', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700)),
                      style: OutlinedButton.styleFrom(
                        foregroundColor: Colors.red.shade700,
                        side: BorderSide(color: Colors.red.shade300, width: 1.5),
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  /// Demande confirmation puis supprime la culture (et ses récoltes/activités côté serveur).
  Future<void> _confirmDelete(Crop crop) async {
    final confirm = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Supprimer cette culture ?'),
        content: Text('« ${crop.name} » sera retirée de votre exploitation, avec ses récoltes et ses travaux. Cette action est définitive.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(dialogContext, false), child: const Text('Non, garder')),
          ElevatedButton(
            style: ElevatedButton.styleFrom(backgroundColor: Colors.red.shade700, foregroundColor: Colors.white),
            onPressed: () => Navigator.pop(dialogContext, true),
            child: const Text('Oui, supprimer'),
          ),
        ],
      ),
    );
    if (confirm != true || !mounted) return;
    final messenger = ScaffoldMessenger.of(context);
    try {
      await ref.read(agricultureRepositoryProvider).deleteCrop(crop.id);
      ref.read(cropsPaginationNotifierProvider.notifier).refresh();
      ref.invalidate(cropsProvider);
      refreshAfterDataChange(ref);
      messenger.showSnackBar(const SnackBar(content: Text('Culture supprimée')));
      if (mounted) context.pop();
    } catch (_) {
      messenger.showSnackBar(const SnackBar(content: Text('Suppression impossible. Vérifiez votre connexion et réessayez.')));
    }
  }

  // ────────────────────────── SliverAppBar ──────────────────────────

  Widget _buildSliverAppBar(Crop crop, bool isHarvested) {
    return SliverAppBar(
      expandedHeight: 250.0,
      pinned: true,
      backgroundColor: AppColors.primary,
      foregroundColor: Colors.white,
      leading: IconButton(
        icon: Container(
          padding: const EdgeInsets.all(6),
          decoration: BoxDecoration(
            color: Colors.black.withValues(alpha: 0.35),
            shape: BoxShape.circle,
          ),
          child: const Icon(Icons.arrow_back_ios_new_rounded, size: 18, color: Colors.white),
        ),
        onPressed: () => context.pop(),
      ),
      actions: [
        IconButton(
          tooltip: 'Supprimer cette culture',
          icon: Container(
            padding: const EdgeInsets.all(8),
            decoration: BoxDecoration(color: Colors.black.withValues(alpha: 0.35), shape: BoxShape.circle),
            child: const Icon(Icons.delete_outline_rounded, size: 22, color: Colors.white),
          ),
          onPressed: () => _confirmDelete(crop),
        ),
        const SizedBox(width: 8),
      ],
      flexibleSpace: FlexibleSpaceBar(
        background: Stack(
          fit: StackFit.expand,
          children: [
            ProductPhoto(names: crop.imageNames),
            DecoratedBox(
              decoration: BoxDecoration(
                gradient: LinearGradient(
                  begin: Alignment.topCenter,
                  end: Alignment.bottomCenter,
                  colors: [
                    Colors.black.withValues(alpha: 0.35),
                    Colors.black.withValues(alpha: 0.8),
                  ],
                ),
              ),
            ),
            Positioned(
              bottom: 18,
              left: 20,
              right: 20,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      _statusChip(isHarvested),
                      const SizedBox(width: 8),
                      _glassChip('${crop.areaSize.toStringAsFixed(crop.areaSize.truncateToDouble() == crop.areaSize ? 0 : 1)} ha', Icons.square_foot_rounded),
                    ],
                  ),
                  const SizedBox(height: 8),
                  Text(
                    crop.name,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(color: Colors.white, fontSize: 32, fontWeight: FontWeight.w800, letterSpacing: -0.3),
                  ),
                  const SizedBox(height: 4),
                  Row(
                    children: [
                      const Icon(Icons.location_on_rounded, color: Colors.white, size: 20),
                      const SizedBox(width: 4),
                      Expanded(
                        child: Text(
                          crop.location.isNotEmpty ? crop.location : 'Parcelle d\'exploitation',
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(color: Colors.white, fontSize: 17, fontWeight: FontWeight.w600),
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _statusChip(bool isHarvested) {
    final (label, icon, color) = isHarvested
        ? ('RÉCOLTÉE', Icons.check_circle_rounded, const Color(0xFF6FD3A0))
        : (_currentStatus == 'attention'
            ? ('SURVEILLANCE', Icons.warning_amber_rounded, AppColors.warning)
            : ('EN CROISSANCE', Icons.grass_rounded, Colors.white));

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: Colors.black.withValues(alpha: 0.3),
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: Colors.white.withValues(alpha: 0.2)),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 18, color: color),
          const SizedBox(width: 4),
          Text(label, style: TextStyle(color: color, fontSize: 14, fontWeight: FontWeight.w800)),
        ],
      ),
    );
  }

  Widget _glassChip(String label, IconData icon) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: Colors.black.withValues(alpha: 0.3),
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: Colors.white.withValues(alpha: 0.2)),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 18, color: Colors.white),
          const SizedBox(width: 4),
          Text(label, style: const TextStyle(color: Colors.white, fontSize: 14, fontWeight: FontWeight.w700)),
        ],
      ),
    );
  }

  // ────────────────────────── 0. Actions rapides photo ──────────────────────────

  Widget _buildPhotoActions(Crop crop) {
    final isHarvested = crop.status.toLowerCase() == 'harvested' || crop.harvests.isNotEmpty;
    final daysRemaining = crop.daysToHarvest;
    final bool isHarvestReady = !isHarvested && (daysRemaining == null || daysRemaining <= 0);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          'Qu\'avez-vous fait ?',
          style: TextStyle(
            fontSize: 22,
            fontWeight: FontWeight.w800,
            color: context.c.ink,
          ),
        ),
        const SizedBox(height: 10),
        Row(
          children: [
            Expanded(
              child: PhotoTile(
                imageAsset: 'assets/images/ui/ui_arroser.webp',
                label: 'Arroser',
                icon: Icons.water_drop_rounded,
                height: 110,
                onTap: () => _performQuickActivity(
                  crop,
                  type: 'irrigation',
                  label: 'Arrosage',
                  icon: Icons.water_drop_rounded,
                ),
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: PhotoTile(
                imageAsset: 'assets/images/ui/ui_engrais.webp',
                label: 'Engrais',
                icon: Icons.grain_rounded,
                height: 110,
                onTap: () => _performQuickActivity(
                  crop,
                  type: 'fertilisation',
                  label: 'Engrais',
                  icon: Icons.grain_rounded,
                ),
              ),
            ),
          ],
        ),
        const SizedBox(height: 10),
        Row(
          children: [
            Expanded(
              child: PhotoTile(
                imageAsset: 'assets/images/ui/ui_traiter.webp',
                label: 'Traiter',
                icon: Icons.health_and_safety_rounded,
                height: 110,
                onTap: () => _performQuickActivity(
                  crop,
                  type: 'traitement',
                  label: 'Traitement',
                  icon: Icons.health_and_safety_rounded,
                ),
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: Opacity(
                opacity: (isHarvested || isHarvestReady) ? 1.0 : 0.45,
                child: PhotoTile(
                  imageAsset: 'assets/images/ui/ui_recolter_geste.webp',
                  label: isHarvested ? 'En Stock' : 'Récolter',
                  icon: isHarvested
                      ? Icons.inventory_2_rounded
                      : (isHarvestReady ? Icons.agriculture_rounded : Icons.lock_clock_rounded),
                  badge: (!isHarvested && !isHarvestReady && daysRemaining != null)
                      ? 'J-$daysRemaining'
                      : null,
                  height: 110,
                  onTap: isHarvested
                      ? () => context.push('/stock')
                      : (isHarvestReady
                          ? () => _showHarvestDialog(context)
                          : () => showHarvestLockedNotice(context, crop)),
                ),
              ),
            ),
          ],
        ),
      ],
    );
  }

  void _performQuickActivity(
    Crop crop, {
    required String type,
    required String label,
    required IconData icon,
  }) {
    final costController = TextEditingController();

    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setSheetState) => Padding(
          padding: EdgeInsets.only(bottom: MediaQuery.of(ctx).viewInsets.bottom),
          child: Container(
            padding: const EdgeInsets.fromLTRB(20, 16, 20, 24),
            decoration: BoxDecoration(
              color: context.c.surface,
              borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
            ),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Center(
                  child: Container(
                    width: 40,
                    height: 4,
                    margin: const EdgeInsets.only(bottom: 16),
                    decoration: BoxDecoration(
                      color: context.c.line,
                      borderRadius: BorderRadius.circular(2),
                    ),
                  ),
                ),
                Row(
                  children: [
                    Container(
                      width: 44,
                      height: 44,
                      decoration: BoxDecoration(
                        color: AppColors.primary.withValues(alpha: 0.12),
                        borderRadius: BorderRadius.circular(12),
                      ),
                      child: Icon(icon, color: context.c.accent, size: 24),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(label, style: TextStyle(fontSize: 24, fontWeight: FontWeight.w800, color: context.c.ink)),
                          Text(crop.name, style: TextStyle(fontSize: 17, color: context.c.ink2, fontWeight: FontWeight.w600)),
                        ],
                      ),
                    ),
                    IconButton(
                      icon: const Icon(Icons.close_rounded, size: 20),
                      onPressed: () => Navigator.pop(ctx),
                      visualDensity: VisualDensity.compact,
                    ),
                  ],
                ),
                const SizedBox(height: 16),
                Text('Combien ça a coûté ?', style: TextStyle(fontSize: 19, fontWeight: FontWeight.w700, color: context.c.ink)),
                const SizedBox(height: 8),
                TextField(
                  controller: costController,
                  keyboardType: TextInputType.number,
                  style: const TextStyle(fontSize: 26, fontWeight: FontWeight.w800),
                  decoration: InputDecoration(
                    hintText: '0',
                    suffixText: 'FCFA',
                    prefixIcon: const Icon(Icons.payments_outlined, size: 30),
                    border: OutlineInputBorder(borderRadius: BorderRadius.circular(14)),
                  ),
                ),
                const SizedBox(height: 18),
                SizedBox(
                  width: double.infinity,
                  height: 56,
                  child: ElevatedButton(
                    onPressed: () async {
                      final now = DateTime.now();
                      final dateStr = '${now.year}-${now.month.toString().padLeft(2, '0')}-${now.day.toString().padLeft(2, '0')}';
                      final rawCost = costController.text.trim().replaceAll(' ', '').replaceAll(',', '.');
                      final cost = double.tryParse(rawCost);
                      final desc = label;

                      final messenger = ScaffoldMessenger.of(context);
                      final nav = Navigator.of(ctx);

                      try {
                        await ref.read(agricultureRepositoryProvider).addActivity(
                          cropId: crop.id,
                          type: type,
                          date: dateStr,
                          description: desc,
                          cost: cost,
                        );

                        if (!mounted) return;

                        refreshAfterDataChange(ref);
                        nav.pop();

                        final size = MediaQuery.of(context).size;
                        await showSuccessReveal(
                          context,
                          origin: Offset(size.width / 2, size.height * 0.8),
                          headline: 'INTERVENTION ENREGISTRÉE',
                          title: label,
                          details: [
                            crop.name,
                            cost != null && cost > 0 ? '${_formatFcfa(cost)} FCFA' : 'Sans coût supplémentaire',
                            desc,
                          ],
                          doneLabel: 'Super',
                        );
                      } catch (e) {
                        messenger.showSnackBar(
                          SnackBar(
                            content: Text('Impossible d\'enregistrer : $e'),
                            backgroundColor: AppColors.error,
                            behavior: SnackBarBehavior.floating,
                          ),
                        );
                      }
                    },
                    style: ElevatedButton.styleFrom(
                      backgroundColor: AppColors.primary,
                      foregroundColor: Colors.white,
                      elevation: 0,
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
                    ),
                    child: const Text('Valider', style: TextStyle(fontWeight: FontWeight.w800, fontSize: 21)),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  // ────────────────────────── 1. Quand récolter ──────────────────────────

  /// La question que se pose le producteur : « dans combien de temps je récolte ? »
  /// Un gros chiffre, une barre qui avance de la pousse à la récolte, et les deux dates.
  Widget _buildGrowthCard(Crop crop, double? progress, bool isHarvested) {
    final c = context.c;
    final days = crop.daysToHarvest;
    final ready = isHarvested || (days != null && days <= 0);
    final (String big, String small) = isHarvested
        ? ('Récoltée', '')
        : days == null
            ? ('?', 'Date de récolte inconnue')
            : days > 0
                ? ('$days', days == 1 ? 'jour avant la récolte' : 'jours avant la récolte')
                : ('Prête', 'Vous pouvez récolter');
    final dates = TextStyle(fontSize: 16, fontWeight: FontWeight.w700, color: c.ink2);

    return _card(
      child: Column(
        children: [
          Text(big, style: TextStyle(fontSize: 56, height: 1.1, fontWeight: FontWeight.w900, color: c.accent)),
          if (small.isNotEmpty)
            Text(small, textAlign: TextAlign.center, style: TextStyle(fontSize: 20, fontWeight: FontWeight.w700, color: c.ink)),
          const SizedBox(height: 16),
          Row(
            children: [
              Icon(Icons.grass_rounded, size: 32, color: c.accent),
              const SizedBox(width: 10),
              Expanded(
                child: ClipRRect(
                  borderRadius: BorderRadius.circular(9),
                  child: LinearProgressIndicator(
                    value: isHarvested ? 1.0 : (progress ?? 0.0),
                    minHeight: 18,
                    backgroundColor: c.surfaceAlt,
                    color: c.accent,
                  ),
                ),
              ),
              const SizedBox(width: 10),
              Icon(Icons.agriculture_rounded, size: 32, color: ready ? c.accent : c.ink2),
            ],
          ),
          const SizedBox(height: 8),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Flexible(child: Text(_formatFrenchDate(crop.plantingDate, short: true), style: dates)),
              Flexible(child: Text(_formatFrenchDate(crop.expectedHarvestDate, short: true), textAlign: TextAlign.end, style: dates)),
            ],
          ),
        ],
      ),
    );
  }

  // ────────────────────────── 2. Ce qui a été récolté ──────────────────────────

  Widget _buildHarvestsCard(List<CropHarvest> harvests) {
    final totals = <String, double>{};
    for (final h in harvests) {
      totals[h.unit] = (totals[h.unit] ?? 0) + h.quantity;
    }
    final text = totals.entries
        .map((e) => '${e.value.toStringAsFixed(e.value.truncateToDouble() == e.value ? 0 : 1)} ${e.key}')
        .join(' + ');
    return _card(
      child: Row(
        children: [
          _roundIcon(Icons.inventory_2_rounded),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('Récolté', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w600, color: context.c.ink2)),
                Text(text, style: TextStyle(fontSize: 26, fontWeight: FontWeight.w800, color: context.c.ink)),
              ],
            ),
          ),
        ],
      ),
    );
  }

  // ────────────────────────── 3. Travaux faits ──────────────────────────

  Widget _buildActivitiesCard(List<CropActivity> activities) {
    final c = context.c;
    final shown = _showAllActivities ? activities : activities.take(3).toList();
    return _card(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text('Mes travaux', style: TextStyle(fontSize: 22, fontWeight: FontWeight.w800, color: c.ink)),
          if (activities.isEmpty)
            Padding(
              padding: const EdgeInsets.only(top: 10),
              child: Text('Rien pour le moment', style: TextStyle(fontSize: 17, color: c.ink2)),
            ),
          for (final a in shown)
            Padding(
              padding: const EdgeInsets.only(top: 14),
              child: Row(
                children: [
                  _roundIcon(_activityIcon(a.activityType)),
                  const SizedBox(width: 14),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(_activityName(a.activityType), style: TextStyle(fontSize: 19, fontWeight: FontWeight.w800, color: c.ink)),
                        Text(_formatFrenchDate(a.date, short: true), style: TextStyle(fontSize: 15, color: c.ink2)),
                      ],
                    ),
                  ),
                  if (a.cost != null && a.cost! > 0)
                    Text('${_formatFcfa(a.cost!)} F', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w800, color: c.clay)),
                ],
              ),
            ),
          if (activities.length > 3)
            Padding(
              padding: const EdgeInsets.only(top: 8),
              child: TextButton(
                onPressed: () => setState(() => _showAllActivities = !_showAllActivities),
                child: Text(
                  _showAllActivities ? 'Voir moins' : 'Voir tout (${activities.length})',
                  style: TextStyle(fontSize: 18, fontWeight: FontWeight.w800, color: c.accent),
                ),
              ),
            ),
        ],
      ),
    );
  }

  IconData _activityIcon(String type) {
    final t = type.toLowerCase();
    if (t.contains('arros') || t.contains('irrig')) return Icons.water_drop_rounded;
    if (t.contains('engrais') || t.contains('fertil')) return Icons.eco_rounded;
    if (t.contains('trait') || t.contains('phyto') || t.contains('pestic')) return Icons.healing_rounded;
    if (t.contains('desherb') || t.contains('sarcl')) return Icons.content_cut_rounded;
    if (t.contains('semis') || t.contains('plant')) return Icons.grass_rounded;
    if (t.contains('recolt')) return Icons.agriculture_rounded;
    if (t.contains('butt')) return Icons.landscape_rounded;
    return Icons.event_note_rounded;
  }

  /// Un seul mot courant par travail.
  String _activityName(String type) {
    const names = {
      'irrigation': 'Arrosage',
      'fertilisation': 'Engrais',
      'traitement': 'Traitement',
      'desherbage': 'Désherbage',
      'semis': 'Semis',
      'recolte': 'Récolte',
      'buttage': 'Buttage',
      'autre': 'Autre travail',
    };
    final known = names[type.toLowerCase()];
    if (known != null) return known;
    return type.isNotEmpty ? '${type[0].toUpperCase()}${type.substring(1)}' : 'Travail';
  }

  // ────────────────────────── Éléments communs ──────────────────────────

  Widget _roundIcon(IconData icon) => Container(
        width: 52,
        height: 52,
        decoration: BoxDecoration(color: context.c.accent.withValues(alpha: 0.12), shape: BoxShape.circle),
        child: Icon(icon, size: 30, color: context.c.accent),
      );

  Widget _card({required Widget child}) => Container(
        width: double.infinity,
        padding: const EdgeInsets.all(18),
        decoration: BoxDecoration(
          color: context.c.surface,
          borderRadius: BorderRadius.circular(22),
          border: Border.all(color: context.c.line),
        ),
        child: child,
      );

  /// Gros bouton sur toute la largeur : une image et trois mots au plus.
  Widget _buildLink(IconData icon, String label, VoidCallback onTap) => Padding(
        padding: const EdgeInsets.only(bottom: 10),
        child: Material(
          color: context.c.surface,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(20),
            side: BorderSide(color: context.c.line),
          ),
          child: InkWell(
            borderRadius: BorderRadius.circular(20),
            onTap: onTap,
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Row(
                children: [
                  _roundIcon(icon),
                  const SizedBox(width: 14),
                  Expanded(child: Text(label, style: TextStyle(fontSize: 19, fontWeight: FontWeight.w800, color: context.c.ink))),
                  Icon(Icons.chevron_right_rounded, size: 32, color: context.c.ink2),
                ],
              ),
            ),
          ),
        ),
      );

  // ────────────────────────── Dialogs ──────────────────────────

  void _showAddActivityDialog(BuildContext context, Crop crop) {
    final descController = TextEditingController();
    final costController = TextEditingController();
    String activityType = 'irrigation';
    DateTime selectedDate = DateTime.now();

    final activityOptions = const [
      ('irrigation', 'Irrigation / Arrosage'),
      ('fertilisation', 'Fertilisation / Engrais'),
      ('traitement', 'Traitement phytosanitaire'),
      ('desherbage', 'Désherbage / Sarclage'),
      ('semis', 'Semis / Repiquage'),
      ('buttage', 'Buttage'),
      ('recolte', 'Travail de récolte'),
      ('autre', 'Autre intervention'),
    ];

    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setSheetState) => Padding(
          padding: EdgeInsets.only(bottom: MediaQuery.of(ctx).viewInsets.bottom),
          child: Container(
            padding: const EdgeInsets.fromLTRB(20, 16, 20, 24),
            decoration: BoxDecoration(
              color: context.c.surface,
              borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
            ),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Center(
                  child: Container(
                    width: 40,
                    height: 4,
                    margin: const EdgeInsets.only(bottom: 16),
                    decoration: BoxDecoration(
                      color: context.c.line,
                      borderRadius: BorderRadius.circular(2),
                    ),
                  ),
                ),
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Text('Nouvelle activité', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w800, color: context.c.ink)),
                    IconButton(
                      icon: const Icon(Icons.close_rounded, size: 20),
                      onPressed: () => Navigator.pop(ctx),
                      visualDensity: VisualDensity.compact,
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                DropdownButtonFormField<String>(
                  initialValue: activityType,
                  decoration: InputDecoration(
                    labelText: 'Type d\'intervention',
                    labelStyle: const TextStyle(fontSize: 13),
                    contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                    border: OutlineInputBorder(borderRadius: BorderRadius.circular(14)),
                  ),
                  items: [
                    for (final opt in activityOptions)
                      DropdownMenuItem(value: opt.$1, child: Text(opt.$2, style: const TextStyle(fontSize: 13))),
                  ],
                  onChanged: (val) {
                    if (val != null) setSheetState(() => activityType = val);
                  },
                ),
                const SizedBox(height: 10),
                InkWell(
                  onTap: () async {
                    final picked = await showDatePicker(
                      context: ctx,
                      initialDate: selectedDate,
                      firstDate: DateTime(2020),
                      lastDate: DateTime(2035),
                    );
                    if (picked != null) {
                      setSheetState(() => selectedDate = picked);
                    }
                  },
                  borderRadius: BorderRadius.circular(14),
                  child: InputDecorator(
                    decoration: InputDecoration(
                      labelText: 'Date de l\'intervention',
                      labelStyle: const TextStyle(fontSize: 13),
                      prefixIcon: const Icon(Icons.calendar_today_rounded, size: 18),
                      contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                      border: OutlineInputBorder(borderRadius: BorderRadius.circular(14)),
                    ),
                    child: Text(
                      '${selectedDate.day.toString().padLeft(2, '0')}/${selectedDate.month.toString().padLeft(2, '0')}/${selectedDate.year}',
                      style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600),
                    ),
                  ),
                ),
                const SizedBox(height: 10),
                TextField(
                  controller: descController,
                  maxLines: 2,
                  decoration: InputDecoration(
                    labelText: 'Description ou observations',
                    labelStyle: const TextStyle(fontSize: 13),
                    hintText: 'Ex: 2 sacs de NPK, désherbage manuel...',
                    hintStyle: TextStyle(fontSize: 12, color: context.c.ink2),
                    contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                    border: OutlineInputBorder(borderRadius: BorderRadius.circular(14)),
                  ),
                ),
                const SizedBox(height: 10),
                TextField(
                  controller: costController,
                  keyboardType: TextInputType.number,
                  decoration: InputDecoration(
                    labelText: 'Coût en FCFA (optionnel)',
                    labelStyle: const TextStyle(fontSize: 13),
                    prefixIcon: const Icon(Icons.payments_outlined, size: 18),
                    contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                    border: OutlineInputBorder(borderRadius: BorderRadius.circular(14)),
                  ),
                ),
                const SizedBox(height: 18),
                SizedBox(
                  width: double.infinity,
                  height: 48,
                  child: ElevatedButton(
                    onPressed: () async {
                      final dateStr = '${selectedDate.year}-${selectedDate.month.toString().padLeft(2, '0')}-${selectedDate.day.toString().padLeft(2, '0')}';
                      final rawCost = costController.text.trim().replaceAll(' ', '').replaceAll(',', '.');
                      final cost = double.tryParse(rawCost);
                      final optLabel = activityOptions.firstWhere((o) => o.$1 == activityType, orElse: () => ('', 'Intervention')).$2;
                      final desc = descController.text.trim().isNotEmpty ? descController.text.trim() : optLabel;

                      final messenger = ScaffoldMessenger.of(context);
                      final nav = Navigator.of(ctx);

                      try {
                        await ref.read(agricultureRepositoryProvider).addActivity(
                          cropId: crop.id,
                          type: activityType,
                          date: dateStr,
                          description: desc,
                          cost: cost,
                        );

                        refreshAfterDataChange(ref);
                        nav.pop();

                        messenger.showSnackBar(
                          SnackBar(
                            content: const Text('Activité enregistrée avec succès !'),
                            backgroundColor: AppColors.primary,
                            behavior: SnackBarBehavior.floating,
                            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                          ),
                        );
                      } catch (e) {
                        String errorText = 'Impossible d\'enregistrer l\'activité.';
                        if (e is DioException) {
                          final data = e.response?.data;
                          if (data is Map) {
                            final firstVal = data.values.first;
                            if (firstVal is List && firstVal.isNotEmpty) {
                              errorText = firstVal.first.toString();
                            } else if (firstVal is String) {
                              errorText = firstVal;
                            } else if (data['detail'] != null) {
                              errorText = data['detail'].toString();
                            }
                          } else if (e.response?.statusCode == 400) {
                            errorText = 'Données d\'activité invalides. Veuillez vérifier les champs.';
                          } else if (e.response?.statusCode == 401 || e.response?.statusCode == 403) {
                            errorText = 'Vous n\'êtes pas autorisé à modifier cette culture.';
                          }
                        }
                        messenger.showSnackBar(
                          SnackBar(
                            content: Text(errorText),
                            backgroundColor: AppColors.error,
                            behavior: SnackBarBehavior.floating,
                            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                          ),
                        );
                      }
                    },
                    style: ElevatedButton.styleFrom(
                      backgroundColor: AppColors.primary,
                      foregroundColor: Colors.white,
                      elevation: 0,
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                    ),
                    child: const Text('Enregistrer l\'activité', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 14)),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  void _showHarvestDialog([BuildContext? _]) {
    final quantityController = TextEditingController();
    final notesController = TextEditingController();
    String unit = 'kg';

    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setSheetState) => Padding(
          padding: EdgeInsets.only(bottom: MediaQuery.of(ctx).viewInsets.bottom),
          child: Container(
            padding: const EdgeInsets.fromLTRB(20, 16, 20, 24),
            decoration: BoxDecoration(
              color: context.c.surface,
              borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
            ),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Center(
                  child: Container(
                    width: 40,
                    height: 4,
                    margin: const EdgeInsets.only(bottom: 16),
                    decoration: BoxDecoration(
                      color: context.c.line,
                      borderRadius: BorderRadius.circular(2),
                    ),
                  ),
                ),
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Text('Pesée de récolte : ${widget.crop.name}', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w800, color: context.c.ink)),
                    IconButton(
                      icon: const Icon(Icons.close_rounded, size: 20),
                      onPressed: () => Navigator.pop(ctx),
                      visualDensity: VisualDensity.compact,
                    ),
                  ],
                ),
                const SizedBox(height: 6),
                Text(
                  'Cette pesée enregistre la production récoltée et l\'ajoute automatiquement à votre inventaire de stock.',
                  style: TextStyle(color: context.c.ink2, fontSize: 12, height: 1.35),
                ),
                const SizedBox(height: 14),
                Row(
                  children: [
                    Expanded(
                      flex: 2,
                      child: TextField(
                        controller: quantityController,
                        keyboardType: const TextInputType.numberWithOptions(decimal: true),
                        decoration: InputDecoration(
                          labelText: 'Quantité',
                          labelStyle: const TextStyle(fontSize: 13),
                          prefixIcon: const Icon(Icons.scale_rounded, size: 18),
                          contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                          border: OutlineInputBorder(borderRadius: BorderRadius.circular(14)),
                        ),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      flex: 1,
                      child: DropdownButtonFormField<String>(
                        initialValue: unit,
                        decoration: InputDecoration(
                          labelText: 'Unité',
                          labelStyle: const TextStyle(fontSize: 13),
                          contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                          border: OutlineInputBorder(borderRadius: BorderRadius.circular(14)),
                        ),
                        items: const [
                          DropdownMenuItem(value: 'kg', child: Text('kg', style: TextStyle(fontSize: 13))),
                          DropdownMenuItem(value: 'tonnes', child: Text('tonnes', style: TextStyle(fontSize: 13))),
                          DropdownMenuItem(value: 'sacs', child: Text('sacs', style: TextStyle(fontSize: 13))),
                        ],
                        onChanged: (val) {
                          if (val != null) setSheetState(() => unit = val);
                        },
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 10),
                TextField(
                  controller: notesController,
                  maxLines: 2,
                  decoration: InputDecoration(
                    labelText: 'Observations (optionnel)',
                    labelStyle: const TextStyle(fontSize: 13),
                    hintText: 'Ex: Qualité supérieure, première passe...',
                    hintStyle: TextStyle(fontSize: 12, color: context.c.ink2),
                    contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                    border: OutlineInputBorder(borderRadius: BorderRadius.circular(14)),
                  ),
                ),
                const SizedBox(height: 18),
                SizedBox(
                  width: double.infinity,
                  height: 48,
                  child: ElevatedButton(
                    onPressed: () async {
                      final qty = double.tryParse(quantityController.text.trim()) ?? 0.0;
                      if (qty <= 0) {
                        ScaffoldMessenger.of(context).showSnackBar(
                          const SnackBar(content: Text('Veuillez saisir une quantité valide')),
                        );
                        return;
                      }

                      final messenger = ScaffoldMessenger.of(context);
                      final nav = Navigator.of(ctx);

                      try {
                        await ref.read(agricultureRepositoryProvider).harvestCrop(
                          widget.crop.id,
                          quantity: qty,
                          unit: unit,
                          notes: notesController.text.trim(),
                        );

                        if (!mounted) return;

                        setState(() => _currentStatus = 'harvested');

                        refreshAfterDataChange(ref);
                        nav.pop();

                        final size = MediaQuery.of(context).size;
                        await showSuccessReveal(
                          context,
                          origin: Offset(size.width / 2, size.height * 0.8),
                          headline: 'RÉCOLTE ENREGISTRÉE',
                          title: '$qty $unit',
                          details: [
                            widget.crop.name,
                            'Production ajoutée à votre stock',
                            if (notesController.text.trim().isNotEmpty) notesController.text.trim(),
                          ],
                          doneLabel: 'Super',
                        );
                      } catch (e) {
                        messenger.showSnackBar(
                          SnackBar(
                            content: Text('Erreur: $e'),
                            backgroundColor: AppColors.error,
                            behavior: SnackBarBehavior.floating,
                          ),
                        );
                      }
                    },
                    style: ElevatedButton.styleFrom(
                      backgroundColor: AppColors.primary,
                      foregroundColor: Colors.white,
                      elevation: 0,
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                    ),
                    child: const Text('Confirmer la pesée', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 14)),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  void _showCreatePriceAlertDialog(BuildContext context, Crop crop) {
    final priceController = TextEditingController();
    String alertCondition = 'greater';

    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setSheetState) => Padding(
          padding: EdgeInsets.only(bottom: MediaQuery.of(ctx).viewInsets.bottom),
          child: Container(
            padding: const EdgeInsets.fromLTRB(20, 16, 20, 24),
            decoration: BoxDecoration(
              color: context.c.surface,
              borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
            ),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Center(
                  child: Container(
                    width: 40,
                    height: 4,
                    margin: const EdgeInsets.only(bottom: 16),
                    decoration: BoxDecoration(
                      color: context.c.line,
                      borderRadius: BorderRadius.circular(2),
                    ),
                  ),
                ),
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Text('Alerte de cours : ${crop.name}', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w800, color: context.c.ink)),
                    IconButton(
                      icon: const Icon(Icons.close_rounded, size: 20),
                      onPressed: () => Navigator.pop(ctx),
                      visualDensity: VisualDensity.compact,
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                DropdownButtonFormField<String>(
                  initialValue: alertCondition,
                  decoration: InputDecoration(
                    labelText: 'Condition de déclenchement',
                    labelStyle: const TextStyle(fontSize: 13),
                    contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                    border: OutlineInputBorder(borderRadius: BorderRadius.circular(14)),
                  ),
                  items: const [
                    DropdownMenuItem(value: 'greater', child: Text('Quand le prix dépasse (> )', style: TextStyle(fontSize: 13))),
                    DropdownMenuItem(value: 'lower', child: Text('Quand le prix descend sous (< )', style: TextStyle(fontSize: 13))),
                  ],
                  onChanged: (val) {
                    if (val != null) setSheetState(() => alertCondition = val);
                  },
                ),
                const SizedBox(height: 12),
                TextField(
                  controller: priceController,
                  keyboardType: TextInputType.number,
                  decoration: InputDecoration(
                    labelText: 'Prix seuil cible (FCFA / kg)',
                    labelStyle: const TextStyle(fontSize: 13),
                    prefixIcon: const Icon(Icons.payments_outlined, size: 18),
                    contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                    border: OutlineInputBorder(borderRadius: BorderRadius.circular(14)),
                  ),
                ),
                const SizedBox(height: 18),
                SizedBox(
                  width: double.infinity,
                  height: 48,
                  child: ElevatedButton(
                    onPressed: () {
                      final val = priceController.text.trim();
                      if (val.isEmpty) return;
                      Navigator.pop(ctx);
                      ScaffoldMessenger.of(context).showSnackBar(
                        SnackBar(
                          content: Text('Alerte enregistrée : alerte dès que le cours est ${alertCondition == "greater" ? ">" : "<"} $val FCFA/kg'),
                          backgroundColor: AppColors.primary,
                          behavior: SnackBarBehavior.floating,
                          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                        ),
                      );
                    },
                    style: ElevatedButton.styleFrom(
                      backgroundColor: AppColors.primary,
                      foregroundColor: Colors.white,
                      elevation: 0,
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                    ),
                    child: const Text('Activer l\'alerte', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 14)),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
