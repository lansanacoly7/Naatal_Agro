import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:share_plus/share_plus.dart';

import '../../core/constants/app_constants.dart';
import '../../core/location/location_access.dart';
import '../markets/markets_data.dart' show userLocationProvider;
import '../../features/auth/data/auth_provider.dart';
import '../../features/map/data/parcels.dart' show showMyFieldsProvider;
import '../../features/profile/data/notifications_provider.dart';
import '../../features/profile/data/profile_provider.dart';
import '../../features/profile/domain/profile_model.dart';
import '../../ui/appearance.dart';
import '../../ui/ui.dart';

/// Interrupteur de localisation. Allumé : on redemande l'autorisation si elle avait été refusée (ou on ouvre les réglages
/// du téléphone si elle est bloquée). Éteint : l'application n'utilise plus la position.
class _LocationRow extends ConsumerStatefulWidget {
  const _LocationRow();

  @override
  ConsumerState<_LocationRow> createState() => _LocationRowState();
}

class _LocationRowState extends ConsumerState<_LocationRow> with WidgetsBindingObserver {
  LocationAccess? _access;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _refresh();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  /// Au retour des réglages du téléphone, on relit l'état réel.
  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) _refresh();
  }

  Future<void> _refresh() async {
    final access = await checkLocationAccess(enabledByUser: ref.read(locationEnabledProvider));
    if (mounted) setState(() => _access = access);
  }

  Future<void> _toggle(bool on) async {
    if (_busy) return;
    HapticFeedback.selectionClick();
    setState(() => _busy = true);
    final notifier = ref.read(userLocationProvider.notifier);
    if (on) {
      await notifier.enable();
    } else {
      await notifier.disable();
    }
    await _refresh();
    if (mounted) setState(() => _busy = false);
  }

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    ref.watch(locationEnabledProvider);
    final access = _access;
    final active = access == LocationAccess.granted;
    final subtitle = switch (access) {
      null => 'Position de votre téléphone',
      LocationAccess.granted => 'Active : marchés proches, météo et carte',
      LocationAccess.disabledByUser => 'Désactivée : touchez l\'interrupteur pour l\'activer',
      LocationAccess.denied => 'Refusée : touchez l\'interrupteur pour réessayer',
      LocationAccess.deniedForever => 'Bloquée : touchez pour ouvrir les réglages du téléphone',
      LocationAccess.serviceOff => 'Éteinte sur le téléphone : touchez pour ouvrir les réglages',
    };
    return GroupedRow(
      leading: IconTile(icon: active ? Icons.location_on_rounded : Icons.location_off_rounded, color: active ? c.accent : c.clay),
      title: 'Localisation',
      subtitle: subtitle,
      trailing: Switch.adaptive(value: active, activeTrackColor: c.accent, onChanged: _busy ? null : _toggle),
    );
  }
}

/// Profil : qui je suis, mes quatre rubriques en images, trois réglages ; le reste est rangé dans « Mon compte ».
/// Rien n'est affiché qui ne soit réellement pris en charge par l'application.
class ProfileScreen extends ConsumerWidget {
  const ProfileScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final c = context.c;
    final profile = ref.watch(profileNotifierProvider);
    final unread = ref.watch(unreadNotificationsCountProvider);

    return LargeTitleScaffold(
      title: 'Profil',
      reserveNav: false,
      onRefresh: () => ref.read(profileNotifierProvider.notifier).loadProfile(),
      slivers: [
        SliverToBoxAdapter(
          child: profile.when(
            loading: () => const _ProfileSkeleton(),
            error: (e, _) => Column(
              children: [
                ErrorState(
                  message: 'Votre profil n\'a pas pu être chargé.',
                  onRetry: () => ref.read(profileNotifierProvider.notifier).loadProfile(),
                ),
                // Toujours pouvoir quitter le compte, même si le profil ne charge pas.
                Padding(
                  padding: const EdgeInsets.symmetric(horizontal: Space.gutter),
                  child: PillButton(label: 'Se déconnecter', variant: PillVariant.secondary, expand: true, onPressed: () => ref.read(authStateProvider.notifier).logout()),
                ),
              ],
            ),
            data: (p) => Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Padding(
                  padding: const EdgeInsets.symmetric(horizontal: Space.gutter),
                  child: _IdentityCard(profile: p, onEdit: () => showNaatalSheet<void>(context, builder: (ctx) => _EditProfileSheet(profile: p))),
                ),
                const SizedBox(height: Space.xl),
                Padding(
                  padding: const EdgeInsets.symmetric(horizontal: Space.gutter),
                  child: GridView.count(
                    crossAxisCount: 2,
                    shrinkWrap: true,
                    physics: const NeverScrollableScrollPhysics(),
                    padding: EdgeInsets.zero,
                    mainAxisSpacing: 12,
                    crossAxisSpacing: 12,
                    childAspectRatio: 1.1,
                    children: [
                      _HomeTile(
                        image: 'assets/images/ui/ui_cultures.webp',
                        label: 'Mes cultures',
                        badge: p.cropsCount > 0 ? '${p.cropsCount}' : null,
                        onTap: () => context.go('/agriculture'),
                      ),
                      _HomeTile(
                        image: 'assets/images/ui/ui_premiere_culture.webp',
                        label: 'Mes champs',
                        onTap: () {
                          ref.read(showMyFieldsProvider.notifier).state = true;
                          context.go('/markets');
                        },
                      ),
                      _HomeTile(image: 'assets/images/ui/ui_stock.webp', label: 'Mon stock', onTap: () => context.push('/stock')),
                      _HomeTile(image: 'assets/images/ui/ui_depenses.webp', label: 'Mon argent', onTap: () => context.push('/finances')),
                    ],
                  ),
                ),
                const SectionHeader('Réglages'),
                GroupedList(
                  children: [
                    GroupedRow(
                      leading: IconTile(icon: Icons.notifications_rounded, color: c.accent),
                      title: 'Mes messages',
                      value: unread > 0 ? '$unread nouveau${unread > 1 ? 'x' : ''}' : null,
                      valueColor: c.clay,
                      chevron: true,
                      onTap: () => context.push('/notifications'),
                    ),
                    const _LocationRow(),
                    GroupedRow(
                      leading: IconTile(icon: Icons.contrast_rounded, color: c.slate),
                      title: 'Clair ou sombre',
                      value: appearanceLabel(ref.watch(themeModeProvider)),
                      chevron: true,
                      onTap: () => showNaatalSheet<void>(context, builder: (ctx) => const _AppearanceSheet()),
                    ),
                  ],
                ),
                const SizedBox(height: Space.l),
                const _AccountSection(),
                const SizedBox(height: Space.xl),
                Padding(
                  padding: const EdgeInsets.symmetric(horizontal: Space.gutter),
                  child: PillButton(
                    label: 'Se déconnecter',
                    icon: Icons.logout_rounded,
                    variant: PillVariant.danger,
                    expand: true,
                    onPressed: () async {
                      final ok = await confirmDialog(
                        context,
                        title: 'Se déconnecter ?',
                        message: 'Vous devrez saisir à nouveau votre numéro et votre mot de passe.',
                        confirmLabel: 'Se déconnecter',
                        destructive: true,
                      );
                      if (ok) await ref.read(authStateProvider.notifier).logout();
                    },
                  ),
                ),
                Padding(
                  padding: const EdgeInsets.only(top: Space.l),
                  child: Center(
                    child: Text('${AppConstants.appName} · version ${AppConstants.appVersion}', style: T.caption(color: c.ink2, weight: 500)),
                  ),
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}

/// Une grande image qu'on touche : on la reconnaît sans lire.
class _HomeTile extends StatelessWidget {
  const _HomeTile({required this.image, required this.label, required this.onTap, this.badge});

  final String image;
  final String label;
  final String? badge;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return PressScale(
      onTap: onTap,
      semanticLabel: label,
      child: ClipRRect(
        borderRadius: BorderRadius.circular(24),
        child: Stack(
          fit: StackFit.expand,
          children: [
            Image.asset(image, fit: BoxFit.cover, errorBuilder: (_, __, ___) => ColoredBox(color: c.surfaceAlt)),
            const DecoratedBox(
              decoration: BoxDecoration(
                gradient: LinearGradient(
                  begin: Alignment.topCenter,
                  end: Alignment.bottomCenter,
                  colors: [Colors.transparent, Color(0xD9000000)],
                  stops: [0.45, 1],
                ),
              ),
            ),
            if (badge != null)
              Positioned(
                top: 10,
                right: 10,
                child: Container(
                  constraints: const BoxConstraints(minWidth: 36),
                  height: 36,
                  alignment: Alignment.center,
                  padding: const EdgeInsets.symmetric(horizontal: 8),
                  decoration: BoxDecoration(color: c.accent, borderRadius: BorderRadius.circular(18)),
                  child: Text(badge!, style: TextStyle(color: c.onAccent, fontSize: 18, fontWeight: FontWeight.w900)),
                ),
              ),
            Positioned(
              left: 14,
              right: 14,
              bottom: 12,
              child: Text(label, style: const TextStyle(color: Colors.white, fontSize: 19, fontWeight: FontWeight.w900)),
            ),
          ],
        ),
      ),
    );
  }
}

/// Mot de passe, données personnelles, mentions : repliés, pour ne pas encombrer la page.
class _AccountSection extends ConsumerStatefulWidget {
  const _AccountSection();

  @override
  ConsumerState<_AccountSection> createState() => _AccountSectionState();
}

class _AccountSectionState extends ConsumerState<_AccountSection> {
  bool _open = false;

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final reduced = ref.watch(effectsReducedProvider);
    return Column(
      children: [
        GroupedList(
          children: [
            GroupedRow(
              leading: IconTile(icon: Icons.manage_accounts_rounded, color: c.slate),
              title: 'Mon compte',
              subtitle: 'Mot de passe, mes données',
              trailing: Icon(_open ? Icons.expand_less_rounded : Icons.expand_more_rounded, color: c.ink2),
              onTap: () => setState(() => _open = !_open),
            ),
          ],
        ),
        if (_open) ...[
          const SizedBox(height: Space.s),
          GroupedList(
            children: [
              GroupedRow(
                leading: IconTile(icon: Icons.lock_rounded, color: c.accent),
                title: 'Changer le mot de passe',
                chevron: true,
                onTap: () => showNaatalSheet<void>(context, builder: (ctx) => const _ChangePasswordSheet()),
              ),
              GroupedRow(
                leading: IconTile(icon: Icons.speed_rounded, color: c.slate),
                title: 'Effets réduits',
                subtitle: 'Plus fluide sur un téléphone modeste',
                trailing: Switch.adaptive(
                  value: reduced,
                  activeTrackColor: c.accent,
                  onChanged: (v) {
                    HapticFeedback.selectionClick();
                    ref.read(effectsReducedProvider.notifier).set(v);
                  },
                ),
              ),
              GroupedRow(
                leading: IconTile(icon: Icons.language_rounded, color: c.slate),
                title: 'Langue',
                subtitle: 'Le wolof n\'est pas encore disponible',
                value: 'Français',
              ),
              const _ExportDataRow(),
              GroupedRow(
                leading: IconTile(icon: Icons.policy_rounded, color: c.slate),
                title: 'Politique de confidentialité',
                chevron: true,
                onTap: () => showNaatalSheet<void>(context, builder: (ctx) => const _PolicySheet()),
              ),
              GroupedRow(
                leading: IconTile(icon: Icons.photo_library_rounded, color: c.slate),
                title: 'Crédits photos',
                chevron: true,
                onTap: () => showNaatalSheet<void>(context, builder: (ctx) => const _PhotoCreditsSheet()),
              ),
              GroupedRow(
                leading: IconTile(icon: Icons.delete_forever_rounded, color: c.clay),
                title: 'Supprimer mon compte',
                subtitle: 'Efface définitivement toutes vos données',
                chevron: true,
                onTap: () => showNaatalSheet<void>(context, builder: (ctx) => const _DeleteAccountSheet()),
              ),
            ],
          ),
        ],
      ],
    );
  }
}

/// Squelette fidèle à la page : carte d'identité puis trois groupes de lignes.
class _ProfileSkeleton extends StatelessWidget {
  const _ProfileSkeleton();

  @override
  Widget build(BuildContext context) {
    return const Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Padding(padding: EdgeInsets.symmetric(horizontal: Space.gutter), child: Skeleton(height: 168, radius: 28)),
        SizedBox(height: Space.xl),
        _SkeletonGroup(rows: 3),
        SizedBox(height: Space.xl),
        _SkeletonGroup(rows: 3),
        SizedBox(height: Space.xl),
        _SkeletonGroup(rows: 5),
      ],
    );
  }
}

class _SkeletonGroup extends StatelessWidget {
  const _SkeletonGroup({required this.rows});

  final int rows;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: Space.gutter),
      child: Column(
        children: [
          for (var i = 0; i < rows; i++) ...[
            if (i > 0) const SizedBox(height: Space.s),
            const Skeleton(height: 60, radius: Radii.l),
          ],
        ],
      ),
    );
  }
}

/// Export des données : la ligne reste inactive pendant la requête (pas de double envoi).
class _ExportDataRow extends ConsumerStatefulWidget {
  const _ExportDataRow();

  @override
  ConsumerState<_ExportDataRow> createState() => _ExportDataRowState();
}

class _ExportDataRowState extends ConsumerState<_ExportDataRow> {
  bool _busy = false;

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return GroupedRow(
      leading: IconTile(icon: Icons.download_rounded, color: c.slate),
      title: 'Récupérer mes données',
      subtitle: _busy ? 'Préparation en cours…' : 'Fichier de toutes vos données (JSON)',
      trailing: _busy ? SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2, color: c.accent)) : null,
      chevron: !_busy,
      onTap: _busy ? null : _exportData,
    );
  }

  Future<void> _exportData() async {
    final messenger = ScaffoldMessenger.of(context);
    setState(() => _busy = true);
    try {
      final response = await ref.read(apiClientProvider).get(AppConstants.exportDataEndpoint);
      final data = response.data;
      if (data is! Map) throw Exception('format');
      final summary = '${(data['crops'] as List?)?.length ?? 0} culture(s), ${(data['sales'] as List?)?.length ?? 0} vente(s), ${(data['stock_items'] as List?)?.length ?? 0} produit(s) en stock';
      final json = const JsonEncoder.withIndent('  ').convert(Map<String, dynamic>.from(data));
      messenger.hideCurrentSnackBar();
      try {
        // Fichier JSON via la feuille de partage système (enregistrer, e-mail, WhatsApp…).
        const fileName = 'naatal-agro-donnees.json';
        await SharePlus.instance.share(ShareParams(
          files: [XFile.fromData(utf8.encode(json), mimeType: 'application/json', name: fileName)],
          fileNameOverrides: [fileName],
          subject: 'Mes données Naatal Agro',
          text: summary,
        ));
      } catch (_) {
        // Partage indisponible sur cet appareil : on retombe sur le presse-papiers.
        await Clipboard.setData(ClipboardData(text: json));
        messenger.showSnackBar(SnackBar(content: Text('Données copiées ($summary). Collez-les dans une note ou un e-mail.')));
      }
    } catch (_) {
      messenger.hideCurrentSnackBar();
      messenger.showSnackBar(const SnackBar(content: Text('Impossible de récupérer vos données. Vérifiez votre réseau.')));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }
}

/// Choix de l'apparence : trois grands choix, avec une icône chacun.
class _AppearanceSheet extends ConsumerWidget {
  const _AppearanceSheet();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final c = context.c;
    final current = ref.watch(themeModeProvider);
    const options = [
      (ThemeMode.light, Icons.light_mode_rounded, 'Clair'),
      (ThemeMode.dark, Icons.dark_mode_rounded, 'Sombre'),
      (ThemeMode.system, Icons.brightness_auto_rounded, 'Automatique'),
    ];
    return Padding(
      padding: const EdgeInsets.fromLTRB(Space.xxl, Space.xl, Space.xxl, Space.xl),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text('Apparence', style: T.title(color: c.ink)),
          const SizedBox(height: Space.s),
          Text('Le mode sombre repose les yeux le soir. Certains écrans anciens restent clairs pour l\'instant.', style: T.body(color: c.ink2)),
          const SizedBox(height: Space.l),
          for (final (mode, icon, label) in options) ...[
            PressScale(
              onTap: () {
                HapticFeedback.selectionClick();
                ref.read(themeModeProvider.notifier).set(mode);
              },
              child: Container(
                constraints: const BoxConstraints(minHeight: 64),
                padding: const EdgeInsets.symmetric(horizontal: Space.l),
                decoration: BoxDecoration(
                  color: mode == current ? c.accent.withValues(alpha: 0.12) : c.surface,
                  borderRadius: BorderRadius.circular(Radii.l),
                  border: Border.all(color: mode == current ? c.accent : c.line, width: 2),
                ),
                child: Row(
                  children: [
                    Icon(icon, size: 28, color: mode == current ? c.accent : c.ink2),
                    const SizedBox(width: Space.m),
                    Expanded(child: Text(label, style: T.body(color: c.ink, weight: 700))),
                    if (mode == current) Icon(Icons.check_circle_rounded, color: c.accent),
                  ],
                ),
              ),
            ),
            const SizedBox(height: Space.s),
          ],
        ],
      ),
    );
  }
}

/// Qui je suis, en grand : mon rond avec mes initiales, mon nom, mon village, et un bouton pour corriger.
class _IdentityCard extends StatelessWidget {
  const _IdentityCard({required this.profile, required this.onEdit});

  final UserProfile profile;
  final VoidCallback onEdit;

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return PressScale(
      onTap: onEdit,
      scale: 0.99,
      semanticLabel: 'Modifier mon profil',
      child: Container(
        width: double.infinity,
        padding: const EdgeInsets.all(Space.xl),
        decoration: BoxDecoration(color: c.surface, borderRadius: BorderRadius.circular(30), border: Border.all(color: c.line)),
        child: Column(
          children: [
            Stack(
              clipBehavior: Clip.none,
              children: [
                Container(
                  width: 104,
                  height: 104,
                  alignment: Alignment.center,
                  decoration: BoxDecoration(shape: BoxShape.circle, gradient: LinearGradient(colors: [c.gold, const Color(0xFFF08A6A)])),
                  child: Text(profile.initials, style: T.number(38, color: const Color(0xFF2B1700))),
                ),
                Positioned(
                  right: -4,
                  bottom: -4,
                  child: Container(
                    padding: const EdgeInsets.all(9),
                    decoration: BoxDecoration(color: c.accent, shape: BoxShape.circle, border: Border.all(color: c.surface, width: 3)),
                    child: Icon(Icons.edit_rounded, color: c.onAccent, size: 20),
                  ),
                ),
              ],
            ),
            const SizedBox(height: Space.m),
            Text(
              profile.fullName.isEmpty ? 'Producteur' : profile.fullName,
              textAlign: TextAlign.center,
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
              style: TextStyle(fontSize: 26, fontWeight: FontWeight.w900, color: c.ink),
            ),
            const SizedBox(height: 6),
            Row(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                Icon(Icons.place_rounded, size: 20, color: c.accent),
                const SizedBox(width: 6),
                Flexible(
                  child: Text(
                    profile.location.isEmpty ? 'Région non renseignée' : profile.location,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700, color: c.ink2),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 4),
            Text(profile.phone, style: T.body(color: c.ink2)),
          ],
        ),
      ),
    );
  }
}

class _EditProfileSheet extends ConsumerStatefulWidget {
  const _EditProfileSheet({required this.profile});

  final UserProfile profile;

  @override
  ConsumerState<_EditProfileSheet> createState() => _EditProfileSheetState();
}

class _EditProfileSheetState extends ConsumerState<_EditProfileSheet> {
  late final _name = TextEditingController(text: widget.profile.fullName);
  late final _location = TextEditingController(text: widget.profile.location);
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _name.dispose();
    _location.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    if (_name.text.trim().isEmpty) {
      setState(() => _error = 'Le nom ne peut pas être vide.');
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await ref.read(profileNotifierProvider.notifier).updateProfile(
            fullName: _name.text.trim(),
            location: _location.text.trim(),
          );
      ref.invalidate(profileNotifierProvider);
      if (mounted) Navigator.pop(context);
    } catch (_) {
      if (mounted) {
        setState(() {
          _busy = false;
          _error = 'Modification impossible. Vérifiez votre réseau.';
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return SingleChildScrollView(
      padding: const EdgeInsets.fromLTRB(Space.xxl, Space.xl, Space.xxl, Space.xl),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text('Modifier mon profil', style: T.title(color: c.ink)),
          const SizedBox(height: Space.l),
          TextField(controller: _name, textCapitalization: TextCapitalization.words, decoration: const InputDecoration(labelText: 'Nom complet')),
          const SizedBox(height: Space.m),
          TextField(
            controller: _location,
            textCapitalization: TextCapitalization.words,
            decoration: InputDecoration(
              labelText: 'Région',
              helperText: 'Sert à la météo et aux prix près de chez vous.',
              errorText: _error,
            ),
          ),
          const SizedBox(height: Space.xl),
          PillButton(label: 'Enregistrer', expand: true, loading: _busy, onPressed: _busy ? null : _save),
        ],
      ),
    );
  }
}

String _apiError(Object e, String fallback) {
  if (e is DioException) {
    final data = e.response?.data;
    if (data is Map) {
      for (final v in data.values) {
        if (v is List && v.isNotEmpty) return v.first.toString();
        if (v is String && v.isNotEmpty) return v;
      }
    }
  }
  return fallback;
}

class _ChangePasswordSheet extends ConsumerStatefulWidget {
  const _ChangePasswordSheet();

  @override
  ConsumerState<_ChangePasswordSheet> createState() => _ChangePasswordSheetState();
}

class _ChangePasswordSheetState extends ConsumerState<_ChangePasswordSheet> {
  final _old = TextEditingController();
  final _new = TextEditingController();
  final _confirm = TextEditingController();
  bool _busy = false;
  bool _show = false;
  String? _oldError;
  String? _newError;
  String? _confirmError;
  String? _error;

  @override
  void dispose() {
    _old.dispose();
    _new.dispose();
    _confirm.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    final oldError = _old.text.isEmpty ? 'Saisissez votre mot de passe actuel.' : null;
    final newError = _new.text.length < 8 ? 'Au moins 8 caractères.' : null;
    final confirmError = _new.text != _confirm.text ? 'Les deux mots de passe ne correspondent pas.' : null;
    if (oldError != null || newError != null || confirmError != null) {
      setState(() {
        _oldError = oldError;
        _newError = newError;
        _confirmError = newError == null ? confirmError : null;
        _error = null;
      });
      return;
    }
    setState(() {
      _busy = true;
      _oldError = _newError = _confirmError = _error = null;
    });
    try {
      await ref.read(apiClientProvider).post(AppConstants.changePasswordEndpoint, data: {'old_password': _old.text, 'new_password': _new.text}, queueWhenOffline: false);
      if (!mounted) return;
      Navigator.pop(context);
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Mot de passe changé. Reconnectez-vous.')));
      await ref.read(authStateProvider.notifier).logout();
    } catch (e) {
      if (mounted) {
        setState(() {
          _busy = false;
          _error = _apiError(e, 'Changement impossible. Vérifiez votre réseau.');
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return SingleChildScrollView(
      padding: const EdgeInsets.fromLTRB(Space.xxl, Space.xl, Space.xxl, Space.xl),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text('Changer le mot de passe', style: T.title(color: c.ink)),
          const SizedBox(height: Space.xs),
          Text('Vous serez déconnecté de tous vos appareils.', style: T.body(color: c.ink2)),
          const SizedBox(height: Space.l),
          AutofillGroup(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                TextField(
                  controller: _old,
                  obscureText: !_show,
                  autofillHints: const [AutofillHints.password],
                  textInputAction: TextInputAction.next,
                  decoration: InputDecoration(labelText: 'Mot de passe actuel', errorText: _oldError, errorMaxLines: 3),
                ),
                const SizedBox(height: Space.m),
                TextField(
                  controller: _new,
                  obscureText: !_show,
                  autofillHints: const [AutofillHints.newPassword],
                  textInputAction: TextInputAction.next,
                  decoration: InputDecoration(labelText: 'Nouveau mot de passe', errorText: _newError, errorMaxLines: 3),
                ),
                const SizedBox(height: Space.m),
                TextField(
                  controller: _confirm,
                  obscureText: !_show,
                  autofillHints: const [AutofillHints.newPassword],
                  textInputAction: TextInputAction.done,
                  onSubmitted: (_) => _busy ? null : _save(),
                  decoration: InputDecoration(labelText: 'Confirmer le nouveau mot de passe', errorText: _confirmError, errorMaxLines: 3),
                ),
              ],
            ),
          ),
          const SizedBox(height: Space.xs),
          Align(
            alignment: Alignment.centerLeft,
            child: TextButton.icon(
              onPressed: () => setState(() => _show = !_show),
              icon: Icon(_show ? Icons.visibility_off_rounded : Icons.visibility_rounded, size: 18),
              label: Text(_show ? 'Masquer les mots de passe' : 'Afficher les mots de passe'),
            ),
          ),
          if (_error != null) ...[
            const SizedBox(height: Space.xs),
            Text(_error!, style: T.caption(color: c.clay, weight: 600)),
          ],
          const SizedBox(height: Space.l),
          PillButton(label: 'Changer le mot de passe', expand: true, loading: _busy, onPressed: _busy ? null : _save),
        ],
      ),
    );
  }
}

class _DeleteAccountSheet extends ConsumerStatefulWidget {
  const _DeleteAccountSheet();

  @override
  ConsumerState<_DeleteAccountSheet> createState() => _DeleteAccountSheetState();
}

class _DeleteAccountSheetState extends ConsumerState<_DeleteAccountSheet> {
  final _password = TextEditingController();
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _password.dispose();
    super.dispose();
  }

  Future<void> _delete() async {
    if (_password.text.isEmpty) {
      setState(() => _error = 'Saisissez votre mot de passe pour confirmer.');
      return;
    }
    HapticFeedback.heavyImpact();
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await ref.read(apiClientProvider).post(AppConstants.deleteAccountEndpoint, data: {'password': _password.text}, queueWhenOffline: false);
      if (!mounted) return;
      Navigator.pop(context);
      await ref.read(authStateProvider.notifier).logout();
    } catch (e) {
      if (mounted) {
        setState(() {
          _busy = false;
          _error = _apiError(e, 'Suppression impossible. Vérifiez votre réseau.');
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return SingleChildScrollView(
      padding: const EdgeInsets.fromLTRB(Space.xxl, Space.xl, Space.xxl, Space.xl),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text('Supprimer mon compte', style: T.title(color: c.clay)),
          const SizedBox(height: Space.xs),
          Text(
            'Vos cultures, ventes, stocks, notifications et échanges avec l\'assistant seront effacés définitivement. Cette action ne peut pas être annulée.',
            style: T.body(color: c.ink2),
          ),
          const SizedBox(height: Space.l),
          TextField(controller: _password, obscureText: true, decoration: InputDecoration(labelText: 'Votre mot de passe', errorText: _error, errorMaxLines: 3)),
          const SizedBox(height: Space.xl),
          PillButton(label: 'Supprimer définitivement', variant: PillVariant.danger, expand: true, loading: _busy, onPressed: _busy ? null : _delete),
        ],
      ),
    );
  }
}

class _PolicySheet extends ConsumerStatefulWidget {
  const _PolicySheet();

  @override
  ConsumerState<_PolicySheet> createState() => _PolicySheetState();
}

class _PolicySheetState extends ConsumerState<_PolicySheet> {
  late final Future<String> _text = _load();

  Future<String> _load() async {
    final response = await ref.read(apiClientProvider).get(AppConstants.privacyPolicyEndpoint);
    final data = response.data;
    if (data is Map) return '${data['content'] ?? ''}'.replaceAll('#', '').trim();
    throw Exception('format');
  }

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return SizedBox(
      height: MediaQuery.sizeOf(context).height * 0.75,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(Space.xxl, Space.xl, Space.xxl, Space.m),
            child: Text('Politique de confidentialité', style: T.title(color: c.ink)),
          ),
          Expanded(
            child: FutureBuilder<String>(
              future: _text,
              builder: (context, snap) {
                if (snap.connectionState != ConnectionState.done) {
                  return const Padding(padding: EdgeInsets.all(Space.xxl), child: Skeleton(height: 200, radius: 16));
                }
                if (snap.hasError) {
                  return const ErrorState(compact: true, message: 'Le texte n\'a pas pu être chargé. Vérifiez votre réseau.');
                }
                return SingleChildScrollView(
                  padding: const EdgeInsets.fromLTRB(Space.xxl, 0, Space.xxl, Space.xxl),
                  child: SelectableText(snap.data!, style: T.body(color: c.ink).copyWith(height: 1.5)),
                );
              },
            ),
          ),
        ],
      ),
    );
  }
}

/// Crédits lus dans `assets/data/photo_credits.json` : on met à jour le fichier, pas le code.
class _PhotoCreditsSheet extends StatefulWidget {
  const _PhotoCreditsSheet();

  @override
  State<_PhotoCreditsSheet> createState() => _PhotoCreditsSheetState();
}

class _PhotoCreditsSheetState extends State<_PhotoCreditsSheet> {
  late final Future<Map<String, dynamic>> _data = rootBundle.loadString('assets/data/photo_credits.json').then((s) => jsonDecode(s) as Map<String, dynamic>);

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    return FutureBuilder<Map<String, dynamic>>(
      future: _data,
      builder: (context, snap) {
        if (snap.hasError) return const ErrorState(compact: true, message: 'Les crédits n\'ont pas pu être chargés.');
        if (!snap.hasData) return const SizedBox(height: 240, child: Padding(padding: EdgeInsets.all(Space.xxl), child: Skeleton(height: 200, radius: 16)));
        final data = snap.data!;
        final credits = (data['credits'] as List).cast<Map<String, dynamic>>();
        return _content(context, c, '${data['intro']}', '${data['footnote']}', credits);
      },
    );
  }

  Widget _content(BuildContext context, NaatalColors c, String intro, String footnote, List<Map<String, dynamic>> credits) {
    return SizedBox(
      height: MediaQuery.sizeOf(context).height * 0.75,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(Space.xxl, Space.xl, Space.xxl, Space.m),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('Crédits photos', style: T.title(color: c.ink)),
                const SizedBox(height: Space.xs),
                Text(
                  intro,
                  style: T.caption(color: c.ink2),
                ),
              ],
            ),
          ),
          Expanded(
            child: ListView.separated(
              padding: const EdgeInsets.fromLTRB(Space.xxl, 0, Space.xxl, Space.xxl),
              itemCount: credits.length + 1,
              separatorBuilder: (_, __) => Divider(height: 1, color: c.line),
              itemBuilder: (context, i) {
                if (i == credits.length) {
                  return Padding(
                    padding: const EdgeInsets.only(top: Space.l),
                    child: Text(
                      footnote,
                      style: T.caption(color: c.ink2, weight: 400),
                    ),
                  );
                }
                final item = credits[i];
                return Padding(
                  padding: const EdgeInsets.symmetric(vertical: Space.s),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Expanded(
                        flex: 4,
                        child: Text('${item['product']}', style: T.body(color: c.ink, weight: 600)),
                      ),
                      const SizedBox(width: Space.s),
                      Expanded(
                        flex: 6,
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text('${item['author']}', style: T.body(color: c.ink, weight: 500)),
                            Text('${item['license']}', style: T.caption(color: c.accent, weight: 500)),
                          ],
                        ),
                      ),
                    ],
                  ),
                );
              },
            ),
          ),
        ],
      ),
    );
  }
}
