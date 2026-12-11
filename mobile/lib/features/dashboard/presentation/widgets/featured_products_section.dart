import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../../ui/ui.dart';
import '../../../markets/data/markets_provider.dart';
import '../../../markets/data/models/product.dart';
import '../../data/models/dashboard_data.dart';

const _months = [
  'janvier', 'février', 'mars', 'avril', 'mai', 'juin',
  'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre',
];

/// Les cultures du moment dans la région de la personne : ce qu'on récolte, puis ce qu'on sème.
/// La photo remplit la carte ; une pastille de couleur avec une image dit « récolte » ou « à semer ».
class FeaturedProductsSection extends ConsumerWidget {
  const FeaturedProductsSection({super.key, required this.products});

  final List<FeaturedProduct> products;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    if (products.isEmpty) {
      return Text('Rien de particulier à semer ou à récolter ce mois-ci.', style: TextStyle(color: context.c.ink2, fontSize: 15));
    }
    final catalogue = ref.watch(allProductsProvider).valueOrNull ?? const <Product>[];
    final place = products.first.place;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          'En ${_months[DateTime.now().month - 1]}${place.isEmpty ? '' : ', région de $place'}',
          style: TextStyle(color: context.c.ink2, fontSize: 15, fontWeight: FontWeight.w600),
        ),
        const SizedBox(height: 12),
        SizedBox(
          height: 240,
          child: ListView.separated(
            scrollDirection: Axis.horizontal,
            physics: const BouncingScrollPhysics(),
            itemCount: products.length,
            separatorBuilder: (_, __) => const SizedBox(width: 14),
            itemBuilder: (context, index) {
              final product = products[index];
              final full = catalogue.firstWhere(
                (p) => p.name.trim().toLowerCase() == product.name.trim().toLowerCase(),
                orElse: () => Product(
                  id: product.name,
                  name: product.name,
                  category: product.variety,
                  currentPrice: double.tryParse(product.price.replaceAll(RegExp(r'[^0-9.]'), '')) ?? 0.0,
                  trendPercentage: 0.0,
                  imageAsset: product.imageAsset,
                  isTrending: true,
                ),
              );
              return _FeaturedCard(product: product, onTap: () => context.push('/agriculture/culture', extra: full));
            },
          ),
        ),
      ],
    );
  }
}

class _FeaturedCard extends StatelessWidget {
  const _FeaturedCard({required this.product, required this.onTap});

  final FeaturedProduct product;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final harvest = product.reason == 'harvest';
    final badge = harvest ? 'Récolte' : 'À semer';
    return Semantics(
      button: true,
      label: '${product.name}, $badge',
      child: PressScale(
        onTap: onTap,
        child: ClipRRect(
          borderRadius: BorderRadius.circular(26),
          child: SizedBox(
            width: 190,
            child: Stack(
              fit: StackFit.expand,
              children: [
                ProductPhoto(names: [product.name]),
                const DecoratedBox(
                  decoration: BoxDecoration(
                    gradient: LinearGradient(
                      begin: Alignment.topCenter,
                      end: Alignment.bottomCenter,
                      colors: [Colors.transparent, Colors.transparent, Color(0xD9000000)],
                      stops: [0, 0.45, 1],
                    ),
                  ),
                ),
                Positioned(
                  top: 10,
                  left: 10,
                  child: Container(
                    padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 7),
                    decoration: BoxDecoration(
                      color: harvest ? const Color(0xFFFFB300) : const Color(0xFF2E7D32),
                      borderRadius: BorderRadius.circular(30),
                    ),
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Icon(harvest ? Icons.agriculture_rounded : Icons.grass_rounded, size: 20, color: harvest ? Colors.black : Colors.white),
                        const SizedBox(width: 6),
                        Text(badge, style: TextStyle(fontSize: 14, fontWeight: FontWeight.w800, color: harvest ? Colors.black : Colors.white)),
                      ],
                    ),
                  ),
                ),
                Positioned(
                  left: 14,
                  right: 14,
                  bottom: 14,
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Text(
                        product.name,
                        style: const TextStyle(color: Colors.white, fontSize: 21, fontWeight: FontWeight.w900, height: 1.15),
                        maxLines: 2,
                        overflow: TextOverflow.ellipsis,
                      ),
                      if (product.price.isNotEmpty) ...[
                        const SizedBox(height: 4),
                        Text(product.price, style: const TextStyle(color: Colors.white, fontSize: 17, fontWeight: FontWeight.w700)),
                      ],
                    ],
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
