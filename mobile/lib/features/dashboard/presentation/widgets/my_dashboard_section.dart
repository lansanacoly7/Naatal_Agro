import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../../ui/ui.dart';
import '../../../finances/data/finances_provider.dart';
import '../../../inventory/data/models/stock_item.dart';
import '../../../markets/data/markets_provider.dart';
import '../../../markets/data/models/product.dart';
import '../../data/models/dashboard_data.dart';
import 'farm_overview.dart';
import 'my_dashboard_logic.dart';

/// « Mon Dashboard » sur l'accueil : l'argent d'abord, puis le magasin en photos.
class MyDashboardSection extends ConsumerWidget {
  const MyDashboardSection({super.key, required this.stock, required this.prices});

  final List<StockItem> stock;
  final List<MarketPrice> prices;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final finances = ref.watch(financialSummaryProvider).valueOrNull;
    final allProducts = ref.watch(allProductsProvider).valueOrNull ?? const <Product>[];
    final lines = [for (final s in stock) DashboardStockLine(s, findPriceForStock(s.name, prices, allProducts: allProducts))];

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        MoneyCard(
          revenue: finances?.totalRevenue ?? 0,
          expenses: finances?.totalExpenses ?? 0,
          balance: finances?.balance ?? 0,
        ),
        if (lines.isNotEmpty) ...[
          const SizedBox(height: 14),
          SizedBox(
            height: 160,
            child: ListView.separated(
              scrollDirection: Axis.horizontal,
              physics: const BouncingScrollPhysics(),
              itemCount: lines.length,
              separatorBuilder: (_, __) => const SizedBox(width: 12),
              itemBuilder: (_, i) => SizedBox(width: 150, child: StockPhotoTile(line: lines[i])),
            ),
          ),
        ],
        const SizedBox(height: 14),
        SizedBox(
          width: double.infinity,
          height: 52,
          child: OutlinedButton.icon(
            onPressed: () => context.push('/mon_dashboard'),
            style: OutlinedButton.styleFrom(
              side: BorderSide(color: context.c.line),
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(18)),
            ),
            icon: Icon(Icons.dashboard_rounded, color: context.c.ink),
            label: Text('Tout voir', style: TextStyle(color: context.c.ink, fontSize: 16, fontWeight: FontWeight.w700)),
          ),
        ),
      ],
    );
  }
}
