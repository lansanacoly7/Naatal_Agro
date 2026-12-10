import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../../../ui/ui.dart';
import 'my_dashboard_logic.dart';

/// Le portefeuille de l'exploitation : un grand chiffre (ce qu'il reste), deux barres qu'on compare d'un
/// coup d'œil (gagné, dépensé) et deux gros boutons pour noter une vente ou une dépense.
class MoneyCard extends StatelessWidget {
  const MoneyCard({super.key, required this.revenue, required this.expenses, required this.balance});

  final double revenue;
  final double expenses;
  final double balance;

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final good = balance >= 0;
    final largest = revenue > expenses ? revenue : expenses;
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(20),
      // Fond blanc : les barres verte (gagné) et orange (dépensé) ressortent
      decoration: BoxDecoration(color: c.surface, borderRadius: BorderRadius.circular(30), border: Border.all(color: c.line)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          InkWell(
            onTap: () => context.push('/finances'),
            child: Row(
              children: [
                Icon(Icons.account_balance_wallet_rounded, color: good ? c.accent : c.clay, size: 28),
                const SizedBox(width: 10),
                Expanded(
                  child: Text(
                    good ? 'Il vous reste' : 'Il vous manque',
                    style: TextStyle(color: c.ink2, fontSize: 18, fontWeight: FontWeight.w700),
                  ),
                ),
                Icon(Icons.chevron_right_rounded, color: c.ink2, size: 30),
              ],
            ),
          ),
          const SizedBox(height: 4),
          FittedBox(
            fit: BoxFit.scaleDown,
            alignment: Alignment.centerLeft,
            child: Text(
              '${formatFcfa(balance.abs())} F',
              style: TextStyle(color: good ? c.ink : c.clay, fontSize: 48, fontWeight: FontWeight.w900, letterSpacing: -1),
            ),
          ),
          const SizedBox(height: 14),
          _MoneyBar(label: 'Gagné', icon: Icons.south_west_rounded, amount: revenue, share: largest > 0 ? revenue / largest : 0, color: const Color(0xFF2E9E44)),
          const SizedBox(height: 12),
          _MoneyBar(label: 'Dépensé', icon: Icons.north_east_rounded, amount: expenses, share: largest > 0 ? expenses / largest : 0, color: const Color(0xFFF08C00)),
          const SizedBox(height: 18),
          Row(
            children: [
              Expanded(child: _MoneyButton(label: "J'ai vendu", icon: Icons.sell_rounded, filled: true, onTap: () => context.push('/sell'))),
              const SizedBox(width: 12),
              Expanded(
                child: _MoneyButton(
                  label: "J'ai dépensé",
                  icon: Icons.receipt_long_rounded,
                  onTap: () => context.push('/finances', extra: {'add': 'expense'}),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class _MoneyBar extends StatelessWidget {
  const _MoneyBar({required this.label, required this.icon, required this.amount, required this.share, required this.color});

  final String label;
  final IconData icon;
  final double amount;
  final double share;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        Row(
          children: [
            Icon(icon, color: color, size: 22),
            const SizedBox(width: 6),
            Expanded(child: Text(label, style: TextStyle(color: context.c.ink2, fontSize: 16, fontWeight: FontWeight.w600))),
            Text('${formatFcfa(amount)} F', style: TextStyle(color: context.c.ink, fontSize: 18, fontWeight: FontWeight.w800)),
          ],
        ),
        const SizedBox(height: 6),
        ClipRRect(
          borderRadius: BorderRadius.circular(8),
          child: LinearProgressIndicator(
            value: share.clamp(0.0, 1.0),
            minHeight: 12,
            backgroundColor: context.c.surfaceAlt,
            valueColor: AlwaysStoppedAnimation<Color>(color),
          ),
        ),
      ],
    );
  }
}

class _MoneyButton extends StatelessWidget {
  const _MoneyButton({required this.label, required this.icon, required this.onTap, this.filled = false});

  final String label;
  final IconData icon;
  final VoidCallback onTap;
  final bool filled;

  @override
  Widget build(BuildContext context) {
    final foreground = filled ? context.c.onAccent : context.c.ink;
    return PressScale(
      onTap: onTap,
      semanticLabel: label,
      child: Container(
        height: 76,
        decoration: BoxDecoration(color: filled ? context.c.accent : context.c.surfaceAlt, borderRadius: BorderRadius.circular(20)),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(icon, color: foreground, size: 28),
            const SizedBox(height: 4),
            Text(label, style: TextStyle(color: foreground, fontSize: 15, fontWeight: FontWeight.w800)),
          ],
        ),
      ),
    );
  }
}

/// Un produit du magasin : sa photo, combien il y en a, ce que ça vaut à peu près.
class StockPhotoTile extends StatelessWidget {
  const StockPhotoTile({super.key, required this.line});

  final DashboardStockLine line;

  /// Valeur affichée. Rien quand on n'a aucun prix pour ce produit : mieux vaut se taire qu'inventer.
  static double? worthOf(DashboardStockLine line) => line.price?.marketName == 'Estimation indicative' ? null : line.value;

  @override
  Widget build(BuildContext context) {
    final item = line.item;
    final worth = worthOf(line);
    return PressScale(
      onTap: () => context.push('/sell', extra: {'stockId': item.id}),
      semanticLabel: 'Vendre ${item.name}',
      child: ClipRRect(
        borderRadius: BorderRadius.circular(24),
        child: Stack(
          fit: StackFit.expand,
          children: [
            ProductPhoto(names: [item.name]),
            const DecoratedBox(
              decoration: BoxDecoration(
                gradient: LinearGradient(
                  begin: Alignment.topCenter,
                  end: Alignment.bottomCenter,
                  colors: [Colors.transparent, Color(0x33000000), Color(0xE0000000)],
                  stops: [0, 0.4, 1],
                ),
              ),
            ),
            if (item.alertStatus)
              Positioned(
                top: 8,
                right: 8,
                child: Container(
                  padding: const EdgeInsets.all(7),
                  decoration: const BoxDecoration(color: Color(0xFFFFB300), shape: BoxShape.circle),
                  child: const Icon(Icons.priority_high_rounded, color: Colors.black, size: 20, semanticLabel: 'Stock bas'),
                ),
              ),
            Positioned(
              left: 12,
              right: 12,
              bottom: 10,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    '${formatQty(item.quantity)} ${item.unit}',
                    style: const TextStyle(color: Colors.white, fontSize: 22, fontWeight: FontWeight.w900),
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                  Text(
                    item.name,
                    style: const TextStyle(color: Colors.white, fontSize: 15, fontWeight: FontWeight.w700),
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                  if (worth != null)
                    Text(
                      'environ ${formatFcfa(worth)} F',
                      style: const TextStyle(color: Color(0xFFA7F3A0), fontSize: 14, fontWeight: FontWeight.w700),
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                    ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
