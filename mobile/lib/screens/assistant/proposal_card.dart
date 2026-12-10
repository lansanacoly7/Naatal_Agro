import 'package:flutter/material.dart';

import '../../features/ai/data/models/ai_message.dart';
import '../../ui/ui.dart';

/// « C'est bien ça ? » : ce que l'assistant a compris, montré en grand, avec OUI et NON.
/// Rien n'est enregistré tant que la personne n'a pas touché OUI.
class ProposalCard extends StatelessWidget {
  const ProposalCard({super.key, required this.action, this.onConfirm, this.onCancel, this.now});

  final AiActionData action;
  final VoidCallback? onConfirm;
  final VoidCallback? onCancel;
  final DateTime? now;

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final view = ProposalView.of(action, now ?? DateTime.now());
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Row(
          children: [
            Container(
              width: 56,
              height: 56,
              decoration: BoxDecoration(color: view.color, shape: BoxShape.circle),
              child: Icon(view.icon, size: 30, color: Colors.white),
            ),
            const SizedBox(width: Space.m),
            Expanded(child: Text(view.title, style: T.title(color: c.ink))),
            if (view.product != null)
              ClipRRect(
                borderRadius: BorderRadius.circular(Radii.m),
                child: Image.asset(
                  productImageForName(view.product!),
                  width: 56,
                  height: 56,
                  fit: BoxFit.cover,
                  errorBuilder: (_, __, ___) => const SizedBox.shrink(),
                ),
              ),
          ],
        ),
        const SizedBox(height: Space.m),
        Text(view.main, style: view.main.length > 18 ? T.title(color: c.ink) : T.number(30, color: c.ink)),
        for (final detail in view.details) ...[
          const SizedBox(height: Space.xs),
          Text(detail, style: T.body(color: c.ink2, weight: 600).copyWith(fontSize: 17)),
        ],
        for (final warning in action.warnings) ...[
          const SizedBox(height: Space.s),
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Icon(Icons.warning_amber_rounded, color: c.clay, size: 22),
              const SizedBox(width: Space.s),
              Expanded(child: Text(warning, style: T.body(color: c.clay, weight: 600))),
            ],
          ),
        ],
        const SizedBox(height: Space.l),
        Text('C\'est bien ça ?', textAlign: TextAlign.center, style: T.title(color: c.ink)),
        const SizedBox(height: Space.m),
        Row(
          children: [
            Expanded(child: _Answer(label: 'NON', icon: Icons.close_rounded, color: const Color(0xFFC92A2A), onTap: onCancel)),
            const SizedBox(width: Space.m),
            Expanded(child: _Answer(label: 'OUI', icon: Icons.check_rounded, color: const Color(0xFF2B8A3E), onTap: onConfirm)),
          ],
        ),
      ],
    );
  }
}

class _Answer extends StatelessWidget {
  const _Answer({required this.label, required this.icon, required this.color, required this.onTap});

  final String label;
  final IconData icon;
  final Color color;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) => PressScale(
        onTap: onTap,
        semanticLabel: label,
        child: Container(
          height: 76,
          decoration: BoxDecoration(
            color: onTap == null ? color.withValues(alpha: 0.4) : color,
            borderRadius: BorderRadius.circular(Radii.l),
          ),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Icon(icon, size: 34, color: Colors.white),
              const SizedBox(width: 6),
              Text(label, style: T.title(color: Colors.white).copyWith(fontSize: 24)),
            ],
          ),
        ),
      );
}

/// Ce qu'on montre pour chaque sorte d'opération : une icône, un titre court, l'information principale en grand.
class ProposalView {
  const ProposalView({
    required this.title,
    required this.main,
    required this.icon,
    required this.color,
    this.details = const [],
    this.product,
  });

  final String title;
  final String main;
  final IconData icon;
  final Color color;
  final List<String> details;
  final String? product;

  static ProposalView of(AiActionData action, DateTime now) {
    final p = action.parameters;
    String? text(String key) {
      final value = p[key]?.toString().trim() ?? '';
      return value.isEmpty || value == 'null' ? null : value;
    }

    num? number(String key) => num.tryParse(text(key) ?? '');
    final day = _day(text('date'), now);
    final crop = text('crop_name');

    switch (action.actionType) {
      case 'record_expense':
        final amount = number('amount');
        if (amount == null) break;
        return ProposalView(
          title: 'Dépense',
          main: _money(amount),
          icon: Icons.payments_rounded,
          color: const Color(0xFFD9480F),
          product: crop,
          details: [if (text('description') != null) text('description')!, if (crop != null) crop, if (day != null) day],
        );
      case 'record_sale':
        final quantity = number('quantity');
        final price = number('price_per_unit');
        final product = text('product_name');
        if (quantity == null || price == null || product == null) break;
        final unit = text('unit') ?? '';
        return ProposalView(
          title: 'Vente',
          main: _money(quantity * price),
          icon: Icons.storefront_rounded,
          color: const Color(0xFF2B8A3E),
          product: product,
          details: ['${_plain(quantity)} $unit · $product', '${_money(price)} l\'unité'],
        );
      case 'create_activity':
        final kind = text('activity_type');
        if (kind == null || crop == null) break;
        final cost = number('cost');
        return ProposalView(
          title: kind,
          main: crop,
          icon: _activityIcon(kind),
          color: const Color(0xFF1971C2),
          product: crop,
          details: [if (day != null) day, if (cost != null && cost > 0) 'Coût : ${_money(cost)}'],
        );
      case 'record_harvest':
        final quantity = number('quantity');
        if (quantity == null || crop == null) break;
        return ProposalView(
          title: 'Récolte',
          main: '${_plain(quantity)} ${text('unit') ?? 'kg'}',
          icon: Icons.agriculture_rounded,
          color: const Color(0xFFB08900),
          product: crop,
          details: [crop, if (day != null) day],
        );
    }
    // Autres opérations (stock, rappel, culture…) : le résumé du serveur suffit
    return ProposalView(
      title: 'À confirmer',
      main: action.summary ?? 'Opération',
      icon: Icons.pending_actions_rounded,
      color: const Color(0xFF0B7285),
    );
  }

  static IconData _activityIcon(String kind) {
    final k = kind.toLowerCase();
    if (k.contains('arros') || k.contains('irrig')) return Icons.water_drop_rounded;
    if (k.contains('trait')) return Icons.bug_report_rounded;
    if (k.contains('fertil') || k.contains('engrais')) return Icons.science_rounded;
    if (k.contains('semis') || k.contains('repiqu')) return Icons.grass_rounded;
    return Icons.handyman_rounded;
  }

  static String _plain(num value) => value == value.roundToDouble() ? value.round().toString() : value.toString();

  static String _money(num value) {
    final digits = value.round().toString();
    final out = StringBuffer();
    for (var i = 0; i < digits.length; i++) {
      if (i > 0 && (digits.length - i) % 3 == 0) out.write(' ');
      out.write(digits[i]);
    }
    return '$out FCFA';
  }

  static String? _day(String? iso, DateTime now) {
    final date = iso == null ? null : DateTime.tryParse(iso);
    if (date == null) return null;
    final gap = DateTime(now.year, now.month, now.day).difference(DateTime(date.year, date.month, date.day)).inDays;
    if (gap == 0) return 'Aujourd\'hui';
    if (gap == 1) return 'Hier';
    return '${date.day.toString().padLeft(2, '0')}/${date.month.toString().padLeft(2, '0')}/${date.year}';
  }
}
