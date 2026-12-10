import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../../ui/ui.dart';
import '../../../finances/data/finances_provider.dart';
import '../../../inventory/data/inventory_provider.dart';
import '../../../inventory/data/models/stock_item.dart';
import '../../../markets/data/markets_provider.dart';
import '../../../markets/data/models/product.dart';
import '../../data/dashboard_provider.dart';
import '../../data/models/dashboard_data.dart';
import '../widgets/farm_overview.dart';
import '../widgets/my_dashboard_logic.dart';

/// Vue d'ensemble de l'exploitation, faite pour être comprise sans lire : l'argent, le magasin en photos,
/// les prix du marché.
class MonDashboardScreen extends ConsumerWidget {
  const MonDashboardScreen({
    super.key,
    this.stock,
    this.prices,
  });

  final List<StockItem>? stock;
  final List<MarketPrice>? prices;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final c = context.c;
    final finances = ref.watch(financialSummaryProvider).valueOrNull;
    final effectiveStock = stock ??
        ref.watch(inventoryProvider).valueOrNull ??
        ref.watch(dashboardDataProvider).valueOrNull?.stockItems ??
        const <StockItem>[];
    final effectivePrices = prices ??
        ref.watch(dashboardDataProvider).valueOrNull?.markets ??
        const <MarketPrice>[];
    final allProducts = ref.watch(allProductsProvider).valueOrNull ?? const <Product>[];

    final lines = [
      for (final s in effectiveStock)
        DashboardStockLine(s, findPriceForStock(s.name, effectivePrices, allProducts: allProducts)),
    ];
    final stockWorth = lines.fold<double>(0, (total, l) => total + (StockPhotoTile.worthOf(l) ?? 0));

    return LargeTitleScaffold(
      title: 'Mon exploitation',
      reserveNav: false,
      onRefresh: () async {
        ref.invalidate(financialSummaryProvider);
        ref.invalidate(inventoryProvider);
        ref.invalidate(dashboardDataProvider);
      },
      slivers: [
        SliverToBoxAdapter(
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: Space.gutter),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                MoneyCard(
                  revenue: finances?.totalRevenue ?? 0,
                  expenses: finances?.totalExpenses ?? 0,
                  balance: finances?.balance ?? 0,
                ),

                const _Title(icon: Icons.inventory_2_rounded, text: 'Mon magasin'),
                if (lines.isEmpty)
                  Text('Votre stock est vide.', style: TextStyle(color: c.ink2, fontSize: 17))
                else ...[
                  if (stockWorth > 0) ...[
                    Text(
                      'Il vaut environ ${formatFcfa(stockWorth)} F',
                      style: TextStyle(color: c.ink, fontSize: 20, fontWeight: FontWeight.w800),
                    ),
                    const SizedBox(height: 12),
                  ],
                  GridView.count(
                    crossAxisCount: 2,
                    shrinkWrap: true,
                    physics: const NeverScrollableScrollPhysics(),
                    padding: EdgeInsets.zero,
                    mainAxisSpacing: 12,
                    crossAxisSpacing: 12,
                    childAspectRatio: 0.95,
                    children: [for (final line in lines) StockPhotoTile(line: line)],
                  ),
                ],
                const SizedBox(height: 12),
                PillButton(
                  label: 'Gérer mon stock',
                  icon: Icons.warehouse_rounded,
                  variant: PillVariant.secondary,
                  expand: true,
                  onPressed: () => context.push('/stock'),
                ),

                const _Title(icon: Icons.storefront_rounded, text: 'Prix au marché'),
                if (effectivePrices.isEmpty)
                  Text('Pas encore de prix pour vos cultures.', style: TextStyle(color: c.ink2, fontSize: 17))
                else
                  for (final p in effectivePrices.take(4)) ...[
                    _PriceRow(price: p),
                    const SizedBox(height: 10),
                  ],
                const SizedBox(height: 4),
                PillButton(
                  label: 'Tous les marchés',
                  icon: Icons.map_rounded,
                  variant: PillVariant.secondary,
                  expand: true,
                  onPressed: () => context.go('/markets'),
                ),
                const SizedBox(height: Space.xxl),
              ],
            ),
          ),
        ),
      ],
    );
  }
}

class _Title extends StatelessWidget {
  const _Title({required this.icon, required this.text});

  final IconData icon;
  final String text;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(top: 28, bottom: 12),
      child: Row(
        children: [
          Icon(icon, size: 28, color: context.c.accent),
          const SizedBox(width: 10),
          Expanded(child: Text(text, style: TextStyle(fontSize: 22, fontWeight: FontWeight.w900, color: context.c.ink))),
        ],
      ),
    );
  }
}

/// Un prix : la photo, le nom, le prix du kilo et, quand on la connaît, une flèche qui monte ou descend.
class _PriceRow extends StatelessWidget {
  const _PriceRow({required this.price});

  final MarketPrice price;

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final change = price.changePercent;
    final up = (change ?? 0) > 1;
    final down = (change ?? 0) < -1;

    return PressScale(
      onTap: () => context.push('/price-analysis', extra: {'product': price.productName, 'price': price.price, 'stock': 0.0}),
      child: Container(
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(color: c.surface, borderRadius: BorderRadius.circular(22), border: Border.all(color: c.line)),
        child: Row(
          children: [
            ClipRRect(
              borderRadius: BorderRadius.circular(16),
              child: SizedBox(width: 64, height: 64, child: ProductPhoto(names: [price.productName])),
            ),
            const SizedBox(width: 14),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    price.productName,
                    style: TextStyle(color: c.ink, fontSize: 17, fontWeight: FontWeight.w700),
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                  Text('${formatFcfa(price.price)} F le kilo', style: TextStyle(color: c.ink, fontSize: 20, fontWeight: FontWeight.w900)),
                ],
              ),
            ),
            if (change != null)
              Icon(
                up ? Icons.trending_up_rounded : (down ? Icons.trending_down_rounded : Icons.trending_flat_rounded),
                size: 36,
                color: up ? c.accent : (down ? c.clay : c.ink2),
                semanticLabel: up ? 'En hausse' : (down ? 'En baisse' : 'Stable'),
              ),
          ],
        ),
      ),
    );
  }
}
