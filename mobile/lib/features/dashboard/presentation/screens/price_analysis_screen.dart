import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../../screens/markets/market_sheet.dart' show PriceChart;
import '../../../../screens/markets/markets_data.dart' show PricePoint;
import '../../../../ui/ui.dart';
import '../../../markets/data/markets_provider.dart';
import '../../../markets/data/models/price.dart';

const _months = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'];

String _monthName(DateTime d) => '${_months[d.month - 1]} ${d.year}';

/// Analyse d'un prix, uniquement à partir des vrais relevés : ce que le prix a fait, jamais ce qu'il « va » faire.
/// Les relevés officiels sont mensuels : aucune prévision sérieuse n'est possible avec eux, on n'en affiche pas.
class PriceAnalysisScreen extends ConsumerStatefulWidget {
  final String productName;
  final double currentPrice;
  final double initialStock;

  const PriceAnalysisScreen({
    super.key,
    required this.productName,
    required this.currentPrice,
    this.initialStock = 0.0,
  });

  @override
  ConsumerState<PriceAnalysisScreen> createState() => _PriceAnalysisScreenState();
}

class _PriceAnalysisScreenState extends ConsumerState<PriceAnalysisScreen> {
  late final TextEditingController _stock =
      TextEditingController(text: widget.initialStock > 0 ? widget.initialStock.toStringAsFixed(0) : '');

  @override
  void dispose() {
    _stock.dispose();
    super.dispose();
  }

  static List<PricePoint> _points(List<Price> prices) {
    final points = [
      for (final p in prices)
        if (DateTime.tryParse(p.date) case final DateTime d) PricePoint(date: d, price: p.priceValue),
    ];
    points.sort((a, b) => a.date.compareTo(b.date));
    return points;
  }

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final history = ref.watch(productPriceHistoryProvider(widget.productName));
    final points = _points(history.valueOrNull ?? const []);
    final price = points.isNotEmpty ? points.last.price : widget.currentPrice;
    final quantity = double.tryParse(_stock.text.trim().replaceAll(',', '.')) ?? 0;

    return Scaffold(
      backgroundColor: c.bg,
      body: ListView(
        padding: EdgeInsets.only(bottom: 32 + MediaQuery.paddingOf(context).bottom),
        children: [
          _header(),
          Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                _card(
                  child: Column(
                    children: [
                      Text('1 kilo coûte', style: _text(19, c.ink2)),
                      FittedBox(child: Text('${Fmt.grouped(price)} F', style: _text(52, c.ink, FontWeight.w900))),
                      Text(
                        points.isNotEmpty ? 'Prix officiel de ${_monthName(points.last.date)}' : 'Prix estimé, pas encore vérifié',
                        textAlign: TextAlign.center,
                        style: _text(16, c.ink2),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 14),
                if (history.isLoading)
                  const Center(child: Padding(padding: EdgeInsets.all(24), child: CircularProgressIndicator()))
                else if (points.length < 2)
                  _card(
                    child: Column(
                      children: [
                        Icon(Icons.help_outline_rounded, size: 56, color: c.ink2),
                        const SizedBox(height: 8),
                        Text('Pas assez de vrais prix pour dire s\'il monte ou s\'il baisse.',
                            textAlign: TextAlign.center, style: _text(19, c.ink)),
                      ],
                    ),
                  )
                else ...[
                  _trend(points),
                  const SizedBox(height: 14),
                  _card(child: PriceChart(points: points, color: c.accent)),
                  const SizedBox(height: 14),
                  _extremes(points),
                ],
                const SizedBox(height: 14),
                _card(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text('Combien vaut votre récolte ?', style: _text(20, c.ink, FontWeight.w800)),
                      const SizedBox(height: 10),
                      TextField(
                        controller: _stock,
                        keyboardType: const TextInputType.numberWithOptions(decimal: true),
                        onChanged: (_) => setState(() {}),
                        style: _text(26, c.ink, FontWeight.w800),
                        decoration: const InputDecoration(hintText: '0', suffixText: 'kg'),
                      ),
                      if (quantity > 0) ...[
                        const SizedBox(height: 12),
                        FittedBox(child: Text('≈ ${Fmt.grouped(quantity * price)} F', style: _text(36, c.accent, FontWeight.w900))),
                      ],
                    ],
                  ),
                ),
                const SizedBox(height: 14),
                PillButton(label: 'Demander à Naatal IA', icon: Icons.mic_rounded, expand: true, onPressed: () => context.go('/ai')),
              ],
            ),
          ),
        ],
      ),
    );
  }

  /// Compare le dernier prix à celui d'environ trois mois avant.
  Widget _trend(List<PricePoint> points) {
    final c = context.c;
    final last = points.last;
    final limit = last.date.subtract(const Duration(days: 80));
    final before = points.lastWhere((p) => !p.date.isAfter(limit), orElse: () => points.first);
    final change = before.price > 0 ? (last.price - before.price) / before.price * 100 : 0.0;
    final (IconData icon, String words, Color color) = change > 5
        ? (Icons.trending_up_rounded, 'Le prix monte', c.accent)
        : change < -5
            ? (Icons.trending_down_rounded, 'Le prix baisse', c.clay)
            : (Icons.trending_flat_rounded, 'Le prix bouge peu', c.ink2);
    return _card(
      child: Column(
        children: [
          Icon(icon, size: 72, color: color),
          Text(words, textAlign: TextAlign.center, style: _text(28, color, FontWeight.w900)),
          const SizedBox(height: 10),
          Row(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              _dated(before),
              Padding(
                padding: const EdgeInsets.symmetric(horizontal: 14),
                child: Icon(Icons.arrow_forward_rounded, size: 30, color: c.ink2),
              ),
              _dated(last),
            ],
          ),
        ],
      ),
    );
  }

  Widget _dated(PricePoint p) => Flexible(
        child: Column(
          children: [
            Text('${Fmt.grouped(p.price)} F', style: _text(22, context.c.ink, FontWeight.w800)),
            Text(_monthName(p.date), textAlign: TextAlign.center, style: _text(14, context.c.ink2)),
          ],
        ),
      );

  /// Le mois le moins cher et le mois le plus cher sur un an.
  Widget _extremes(List<PricePoint> points) {
    final since = points.last.date.subtract(const Duration(days: 365));
    final year = points.where((p) => p.date.isAfter(since)).toList();
    final low = year.reduce((a, b) => b.price < a.price ? b : a);
    final high = year.reduce((a, b) => b.price > a.price ? b : a);
    Widget tile(String label, PricePoint p, Color color) => Expanded(
          child: _card(
            child: Column(
              children: [
                Text(label, textAlign: TextAlign.center, style: _text(16, context.c.ink2)),
                FittedBox(child: Text('${Fmt.grouped(p.price)} F', style: _text(28, color, FontWeight.w900))),
                Text(_monthName(p.date), textAlign: TextAlign.center, style: _text(14, context.c.ink2)),
              ],
            ),
          ),
        );
    return Row(
      children: [
        tile('Le moins cher', low, context.c.clay),
        const SizedBox(width: 12),
        tile('Le plus cher', high, context.c.accent),
      ],
    );
  }

  Widget _header() => Stack(
        children: [
          SizedBox(height: 210, width: double.infinity, child: ProductPhoto(names: [widget.productName])),
          Positioned.fill(
            child: DecoratedBox(
              decoration: BoxDecoration(
                gradient: LinearGradient(
                  begin: Alignment.topCenter,
                  end: Alignment.bottomCenter,
                  colors: [Colors.black.withValues(alpha: 0.2), Colors.black.withValues(alpha: 0.8)],
                ),
              ),
            ),
          ),
          Positioned(
            top: MediaQuery.paddingOf(context).top + 8,
            left: 8,
            child: IconButton.filled(
              style: IconButton.styleFrom(backgroundColor: Colors.black45),
              icon: const Icon(Icons.arrow_back_rounded, color: Colors.white),
              onPressed: () => context.pop(),
            ),
          ),
          Positioned(
            bottom: 18,
            left: 20,
            right: 20,
            child: Text(widget.productName, style: _text(34, Colors.white, FontWeight.w900)),
          ),
        ],
      );

  TextStyle _text(double size, Color color, [FontWeight weight = FontWeight.w600]) =>
      TextStyle(fontSize: size, color: color, fontWeight: weight);

  Widget _card({required Widget child}) => Container(
        padding: const EdgeInsets.all(18),
        decoration: BoxDecoration(
          color: context.c.surface,
          borderRadius: BorderRadius.circular(22),
          border: Border.all(color: context.c.line),
        ),
        child: child,
      );
}
