import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../../core/theme/app_theme.dart';
import '../../../calendar/presentation/season_banner.dart';
import '../../../weather/presentation/widgets/weather_widgets.dart';
import '../../../../ui/ui.dart';
import '../../data/dashboard_provider.dart';
import '../widgets/advice_carousel.dart';
import '../widgets/farm_task_card.dart';
import '../widgets/featured_products_section.dart';
import '../widgets/my_fields_banner.dart';
import '../widgets/my_dashboard_section.dart';
import '../widgets/market_prices_section.dart';
import '../../../agriculture/data/agriculture_provider.dart';
import '../../../finances/data/finances_provider.dart';
import '../../data/models/dashboard_data.dart';
import 'package:go_router/go_router.dart';
import '../../../profile/data/profile_provider.dart';
import '../../../profile/data/notifications_provider.dart';

class DashboardScreen extends ConsumerStatefulWidget {
  const DashboardScreen({super.key});

  @override
  ConsumerState<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends ConsumerState<DashboardScreen>
    with SingleTickerProviderStateMixin {
  late AnimationController _fadeController;
  late Animation<double> _fadeAnimation;

  @override
  void initState() {
    super.initState();
    _fadeController = AnimationController(
      duration: const Duration(milliseconds: 800),
      vsync: this,
    );
    _fadeAnimation = CurvedAnimation(parent: _fadeController, curve: Curves.easeOutCubic);
    _fadeController.forward();
  }

  @override
  void dispose() {
    _fadeController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final dashboardAsync = ref.watch(dashboardDataProvider);

    return Scaffold(
      backgroundColor: context.c.bg,
      body: dashboardAsync.when(
        data: (data) => FadeTransition(
          opacity: _fadeAnimation,
          child: _buildContent(context, data),
        ),
        loading: () => Center(
          child: CircularProgressIndicator(color: context.c.accent),
        ),
        error: (error, stack) => _buildErrorState(error),
      ),
    );
  }

  Widget _buildContent(BuildContext context, DashboardData data) {
    // Identité de l'utilisateur connecté : la même source que l'écran Profil
    final profile = ref.watch(profileNotifierProvider).valueOrNull;
    final firstName = (profile?.fullName.trim().split(RegExp(r'\s+')).first) ?? '';
    final location = (profile?.location.trim().isNotEmpty ?? false) ? profile!.location.trim() : 'Sénégal';

    final unreadAlerts = ref.watch(unreadNotificationsCountProvider);

    return RefreshIndicator(
      onRefresh: () async {
        ref.invalidate(dashboardDataProvider);
        ref.read(notificationsProvider.notifier).fetchNotifications();
        await ref.read(profileNotifierProvider.notifier).loadProfile();
      },
      color: context.c.accent,
      child: CustomScrollView(
        physics: const AlwaysScrollableScrollPhysics(parent: BouncingScrollPhysics()),
        slivers: [
        SliverToBoxAdapter(
          child: SafeArea(
            bottom: false,
            child: Padding(
              padding: const EdgeInsets.only(left: 20, right: 20, top: 10, bottom: 100),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  _buildHeader(location, unreadAlerts),
                  const SizedBox(height: 24),
                  Text(
                    firstName.isEmpty ? 'Bonjour' : 'Bonjour, $firstName',
                    style: TextStyle(
                      fontSize: 28,
                      fontWeight: FontWeight.bold,
                      color: context.c.ink,
                    ),
                  ),
                  const SizedBox(height: 20),
                  const LiveWeatherCard(),
                  const SeasonBanner(),
                  const SizedBox(height: 32),
                  const MyFieldsBanner(),
                  _buildSectionTitle('Actions Rapides', domainColor: context.c.accent),
                  const SizedBox(height: 16),
                  _buildQuickActions(context),
                  const SizedBox(height: 32),
                  _buildSectionTitle('Aujourd\'hui', domainColor: context.c.domainCultures),
                  const SizedBox(height: 16),
                  _buildTodayTasks(data.calendarEvents),
                  const SizedBox(height: 32),
                  _buildSectionTitle('Conseils Naatal IA', badgeText: 'POUR VOUS', domainColor: context.c.domainIa),
                  const SizedBox(height: 16),
                  AdviceCarousel(
                    tips: buildAdvice(
                      crops: ref.watch(cropsProvider).valueOrNull ?? const [],
                      stock: data.stockItems,
                      finances: ref.watch(financialSummaryProvider).valueOrNull,
                      prices: data.markets,
                      weather: ref.watch(liveWeatherSummaryProvider),
                      alerts: data.alerts,
                    ),
                  ),
                  const SizedBox(height: 32),
                  _buildSectionTitle(
                    'Prix du Marché',
                    actionLabel: 'Tous les prix >',
                    onActionTap: () => context.go('/markets'),
                    domainColor: context.c.domainMarches,
                  ),
                  const SizedBox(height: 16),
                  MarketPricesSection(markets: data.markets, stocks: data.stockItems),
                  const SizedBox(height: 32),
                  _buildSectionTitle(
                    'Produits en Vedette',
                    actionLabel: 'Voir >',
                    onActionTap: () => context.go('/agriculture'),
                    domainColor: context.c.domainCultures,
                  ),
                  const SizedBox(height: 16),
                  FeaturedProductsSection(products: data.featuredProducts),
                  const SizedBox(height: 32),
                  _buildSectionTitle('Calendrier Agricole', badgeText: _currentMonthLabel(), domainColor: context.c.domainCultures),
                  const SizedBox(height: 16),
                  _buildAgriculturalCalendar(data.calendarEvents),
                  const SizedBox(height: 32),
                  _buildSectionTitle(
                    'Mon Dashboard',
                    domainColor: context.c.domainFinances,
                  ),
                  const SizedBox(height: 16),
                  MyDashboardSection(stock: data.stockItems, prices: data.markets),
                ],
              ),
            ),
          ),
        ),
      ],
    ),
  );
}

  // ─────────────────────────────────────────────
  // HEADER
  // ─────────────────────────────────────────────
  Widget _buildHeader(String location, int unreadAlertsCount) {
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Row(
          children: [
            _buildProfileButton(),
            const SizedBox(width: 12),
            Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'Naatal Agro',
                  style: TextStyle(
                    fontWeight: FontWeight.bold,
                    fontSize: 16,
                    color: context.c.ink,
                  ),
                ),
                Row(
                  children: [
                    Icon(Icons.location_on, size: 12, color: context.c.accent),
                    const SizedBox(width: 4),
                    Text(
                      location,
                      style: TextStyle(
                        color: context.c.ink2,
                        fontSize: 12,
                      ),
                    ),
                  ],
                ),
              ],
            ),
          ],
        ),
        Row(
          children: [
            GestureDetector(
              onTap: () {
                context.push('/map');
              },
              child: Container(
                width: 40,
                height: 40,
                decoration: BoxDecoration(
                  color: context.c.surface,
                  shape: BoxShape.circle,
                  boxShadow: [
                    BoxShadow(color: Colors.black.withValues(alpha: 0.05), blurRadius: 10, offset: const Offset(0, 4)),
                  ],
                ),
                child: Icon(Icons.map_outlined, color: context.c.accent, size: 20),
              ),
            ),
            const SizedBox(width: 12),
            GestureDetector(
              onTap: () {
                context.push('/notifications');
              },
              child: Stack(
                clipBehavior: Clip.none,
                children: [
                  Container(
                    width: 40,
                    height: 40,
                    decoration: BoxDecoration(
                      color: context.c.surface,
                      shape: BoxShape.circle,
                      boxShadow: [
                        BoxShadow(color: Colors.black.withValues(alpha: 0.05), blurRadius: 10, offset: const Offset(0, 4)),
                      ],
                    ),
                    child: Icon(Icons.notifications_outlined, color: context.c.ink, size: 20),
                  ),
                  if (unreadAlertsCount > 0)
                    Positioned(
                      top: -2,
                      right: -2,
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 5, vertical: 2),
                        decoration: BoxDecoration(
                          color: AppColors.error,
                          borderRadius: BorderRadius.circular(10),
                          border: Border.all(color: Colors.white, width: 2),
                        ),
                        child: Text(
                          unreadAlertsCount > 9 ? '9+' : '$unreadAlertsCount',
                          style: const TextStyle(
                            color: Colors.white,
                            fontSize: 10,
                            fontWeight: FontWeight.bold,
                          ),
                        ),
                      ),
                    ),
                ],
              ),
            ),
          ],
        ),
      ],
    );
  }

  /// Le profil s'ouvre depuis ce bouton, en haut à gauche de l'accueil, à la place du logo (il n'est plus dans la barre du bas).
  Widget _buildProfileButton() {
    final initials = ref.watch(profileNotifierProvider).valueOrNull?.initials;
    return Semantics(
      button: true,
      label: 'Mon profil',
      child: GestureDetector(
        onTap: () => context.push('/profile'),
        child: Container(
          width: 48,
          height: 48,
          alignment: Alignment.center,
          decoration: const BoxDecoration(
            shape: BoxShape.circle,
            gradient: LinearGradient(colors: [Color(0xFFE9B949), Color(0xFFF08A6A)]),
          ),
          child: initials == null || initials.isEmpty
              ? const Icon(Icons.person_rounded, color: Color(0xFF2B1700), size: 22)
              : Text(initials, style: const TextStyle(color: Color(0xFF2B1700), fontWeight: FontWeight.w800, fontSize: 14)),
        ),
      ),
    );
  }

  // ─────────────────────────────────────────────
  // QUICK ACTIONS (Refonte Images d'Abord : 6 tuiles photo)
  // ─────────────────────────────────────────────
  Widget _buildQuickActions(BuildContext context) {
    return Column(
      children: [
        Row(
          children: [
            Expanded(
              child: PhotoTile(
                imageAsset: 'assets/images/ui/ui_vendre.webp',
                label: 'Vendre',
                icon: Icons.point_of_sale_rounded,
                domainColor: context.c.domainMarches,
                height: 125,
                onTap: () => context.push('/sell'),
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: PhotoTile(
                imageAsset: 'assets/images/ui/ui_recolter.webp',
                label: 'Récolter',
                icon: Icons.agriculture_rounded,
                domainColor: context.c.domainCultures,
                height: 125,
                onTap: () => context.go('/agriculture'),
              ),
            ),
          ],
        ),
        const SizedBox(height: 12),
        Row(
          children: [
            Expanded(
              child: PhotoTile(
                imageAsset: 'assets/images/ui/ui_stock.webp',
                label: 'Stock',
                icon: Icons.inventory_2_rounded,
                domainColor: context.c.domainStock,
                height: 125,
                onTap: () => context.push('/stock'),
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: PhotoTile(
                imageAsset: 'assets/images/ui/ui_depenses.webp',
                label: 'Dépenses',
                icon: Icons.account_balance_wallet_rounded,
                domainColor: context.c.domainFinances,
                height: 125,
                onTap: () => context.push('/finances'),
              ),
            ),
          ],
        ),
        const SizedBox(height: 12),
        Row(
          children: [
            Expanded(
              child: PhotoTile(
                imageAsset: 'assets/images/ui/ui_marches.webp',
                label: 'Marchés',
                icon: Icons.storefront_rounded,
                domainColor: context.c.domainMarches,
                height: 125,
                onTap: () => context.go('/markets'),
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: PhotoTile(
                imageAsset: 'assets/images/ui/ui_ia.webp',
                label: 'Aide IA',
                icon: Icons.auto_awesome_rounded,
                domainColor: context.c.domainIa,
                height: 125,
                onTap: () => context.go('/ai'),
              ),
            ),
          ],
        ),
      ],
    );
  }

  // L'ancienne méthode _buildMarketPrices a été remplacée par le widget MarketPricesSection


  // ─────────────────────────────────────────────
  // AGRICULTURAL CALENDAR
  // ─────────────────────────────────────────────
  /// Mois courant en français, ex. « OCTOBRE 2026 » (évite d'initialiser les locales intl).
  String _currentMonthLabel() {
    const months = [
      'JANVIER', 'FÉVRIER', 'MARS', 'AVRIL', 'MAI', 'JUIN',
      'JUILLET', 'AOÛT', 'SEPTEMBRE', 'OCTOBRE', 'NOVEMBRE', 'DÉCEMBRE',
    ];
    final now = DateTime.now();
    return '${months[now.month - 1]} ${now.year}';
  }

  Widget _buildAgriculturalCalendar(List<CalendarEvent> events) {
    return Column(
      children: [
        if (events.isEmpty)
          Text(
            'Aucun travail prévu. Ajoutez une culture pour remplir votre calendrier.',
            style: TextStyle(color: context.c.ink2, fontSize: 15, height: 1.4),
          )
        else
          FarmTaskCard(event: events.first),
        const SizedBox(height: 12),
        SizedBox(
          width: double.infinity,
          height: 52,
          child: OutlinedButton.icon(
            onPressed: () => context.push('/calendar'),
            style: OutlinedButton.styleFrom(
              side: BorderSide(color: context.c.line),
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(18)),
            ),
            icon: Icon(Icons.calendar_month_rounded, color: context.c.ink),
            label: Text('Voir le calendrier', style: TextStyle(color: context.c.ink, fontSize: 16, fontWeight: FontWeight.w700)),
          ),
        ),
      ],
    );
  }

  Widget _buildSectionTitle(
    String title, {
    String? actionLabel,
    String? badgeText,
    VoidCallback? onActionTap,
    Color? domainColor,
  }) {
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Expanded(
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              if (domainColor != null) ...[
                Container(
                  width: 4,
                  height: 18,
                  decoration: BoxDecoration(
                    color: domainColor,
                    borderRadius: BorderRadius.circular(2),
                  ),
                ),
                const SizedBox(width: 8),
              ],
              Flexible(
                child: Text(
                  title,
                  style: TextStyle(
                    fontSize: 20,
                    fontWeight: FontWeight.w800,
                    color: context.c.ink,
                  ),
                  overflow: TextOverflow.ellipsis,
                ),
              ),
            ],
          ),
        ),
        if (actionLabel != null)
          GestureDetector(
            onTap: onActionTap,
            child: Padding(
              padding: const EdgeInsets.only(left: 8.0),
              child: Text(
                actionLabel,
                style: TextStyle(
                  fontSize: 14,
                  fontWeight: FontWeight.w700,
                  color: domainColor ?? context.c.accent,
                ),
              ),
            ),
          ),
        if (badgeText != null)
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
            decoration: BoxDecoration(
              color: context.c.surfaceAlt,
              borderRadius: BorderRadius.circular(8),
            ),
            child: Text(
              badgeText,
              style: TextStyle(
                fontSize: 12,
                fontWeight: FontWeight.bold,
                color: context.c.ink2,
              ),
            ),
          ),
      ],
    );
  }

  // ─────────────────────────────────────────────
  // AUJOURD'HUI (Tâches du jour)
  // ─────────────────────────────────────────────
  Widget _buildTodayTasks(List<CalendarEvent> events) {
    if (events.isEmpty) {
      return Container(
        width: double.infinity,
        decoration: BoxDecoration(
          color: context.c.surface,
          borderRadius: BorderRadius.circular(24),
          boxShadow: [
            BoxShadow(
              color: Colors.black.withValues(alpha: 0.03),
              blurRadius: 14,
              offset: const Offset(0, 5),
            ),
          ],
        ),
        child: EmptyState(
          imageAsset: 'assets/images/ui/ui_cultures.webp',
          title: 'Aucune tâche urgente',
          message: 'Vos parcelles sont à jour.',
          actionLabel: 'Calendrier agricole',
          onAction: () => context.push('/calendar'),
          compact: true,
        ),
      );
    }

    final displayEvents = events.take(3).toList();
    return Column(
      children: [
        for (int i = 0; i < displayEvents.length; i++) ...[
          if (i > 0) const SizedBox(height: 12),
          FarmTaskCard(event: displayEvents[i]),
        ],
      ],
    );
  }

  // ─────────────────────────────────────────────
  // ERROR STATE
  // ─────────────────────────────────────────────
  Widget _buildErrorState(Object error) {
    return Center(
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          const Icon(Icons.error_outline, color: AppColors.error, size: 48),
          const SizedBox(height: 16),
          Text(error.toString()),
          ElevatedButton(
            onPressed: () => ref.invalidate(dashboardDataProvider),
            child: const Text('Réessayer'),
          ),
        ],
      ),
    );
  }
}
