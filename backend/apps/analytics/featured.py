"""
« Produits en vedette » : ce qui compte ce mois-ci dans la zone de la personne.

D'abord les cultures qu'on récolte en ce moment, puis celles qu'on sème. Les périodes viennent du calendrier
agricole sourcé (``CropCalendarEntry``) et les prix des seuls relevés réels : rien n'est inventé.
"""
import unicodedata

from django.db.models import Avg
from django.utils import timezone

from apps.agriculture import crop_calendar_sources as calendar_sources
from apps.agriculture.models import CropCalendarEntry
from apps.markets.models import Price, Product


def _plain(text):
    decomposed = unicodedata.normalize('NFKD', text or '')
    return ''.join(c for c in decomposed if not unicodedata.combining(c)).strip().lower()


def _user_zones(location):
    """(région, codes de zones) d'après la localisation « Commune, Région, Sénégal » ; ('', []) si inconnue."""
    parts = {_plain(p) for p in (location or '').split(',')}
    for region, zones in calendar_sources.REGION_ZONES.items():
        if _plain(region) in parts:
            return region, list(zones)
    return '', []


def _covers(month, start, end):
    """La période « de start à end » contient-elle ce mois ? (elle peut passer d'une année à l'autre)"""
    if not start or not end:
        return False
    if start <= end:
        return start <= month <= end
    return month >= start or month <= end


def _same_product(product_name, crop_name):
    """« Oignon Local » est l'oignon du calendrier, « Maïs » est son « Maïs sucré »."""
    product, crop = _plain(product_name), _plain(crop_name)
    return product == crop or product.startswith(crop + ' ') or crop.startswith(product + ' ')


def featured_products(user, today=None, limit=8):
    month = (today or timezone.localdate()).month
    region, zones = _user_zones(user.location)
    entries = CropCalendarEntry.objects.all()
    if zones:
        entries = entries.filter(zone__in=zones + ['all'])

    found = {}
    for entry in entries:
        if _covers(month, entry.harvest_start_month, entry.harvest_end_month):
            reason = 'harvest'
        elif not entry.all_year and _covers(month, entry.sow_start_month, entry.sow_end_month):
            reason = 'sow'
        else:
            continue
        if found.get(entry.crop_key, {}).get('reason') != 'harvest':
            found[entry.crop_key] = {'reason': reason, 'name': entry.crop_name, 'category': entry.category}

    if not found:
        return []

    catalogue = list(Product.objects.all())
    real_prices = Price.objects.exclude(source='generated')
    priced_names = list(real_prices.values_list('product_name', flat=True).distinct())
    zone_names = {z['code']: z['name'] for z in calendar_sources.ZONES}
    # Le nom de la région parle plus à la personne que le nom de la zone agro-écologique
    place = region or (zone_names.get(zones[0]) if zones else '')

    items = []
    for key, crop in found.items():
        product = next((p for p in catalogue if _same_product(p.name, crop['name'])), None)
        price = None
        priced = next((n for n in priced_names if _same_product(n, crop['name'])), None)
        if priced:
            records = real_prices.filter(product_name=priced)
            latest = records.order_by('-date').values_list('date', flat=True).first()
            price = records.filter(date=latest).aggregate(value=Avg('price'))['value']
        items.append({
            'id': str(product.id) if product else key,
            'name': product.name if product else crop['name'],
            'category': product.category if product else crop['category'],
            'imageAsset': product.image_asset if product else '',
            'price': round(float(price)) if price is not None else None,
            'reason': crop['reason'],
            'place': place,
        })

    # Récoltes d'abord ; à raison égale, les produits dont on connaît le prix et dont on a la photo
    items.sort(key=lambda i: (i['reason'] != 'harvest', i['price'] is None, not i['imageAsset'], _plain(i['name'])))
    return items[:limit]
