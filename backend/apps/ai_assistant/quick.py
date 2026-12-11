"""
Compréhension rapide, sans modèle de langage : un agriculteur parle avec peu de mots (« engrais 5000 », « arrosage
tomate », « vendu 50 kilos d'oignon à 400 »). On devine l'intention, on la lui RÉPÈTE, et rien n'est enregistré tant
qu'il n'a pas dit oui. Les réponses directes (prix du marché, date de récolte) viennent de la base : rien à inventer.
"""
import datetime
import re

from django.utils import timezone

from apps.finances.categories import normalize_text


def _plain(text):
    return f" {re.sub(r'[^a-z0-9]+', ' ', normalize_text(text or '')).strip()} "


# Une question ou une demande de conseil n'est jamais une opération à enregistrer
_ASKING = re.compile(
    r" (?:comment|quand|pourquoi|combien|quel|quelle|quels|quelles|est ce|faut il|dois|doit|conseil\w*|savoir|explique\w*|"
    r"c est quoi|peux tu me dire|aide moi a comprendre) ")
# Ces demandes ont leur propre circuit (rappels, suppressions, corrections, stock)
_OTHER = re.compile(r" (?:rappel\w*|supprim\w*|efface\w*|annule\w*|corrige\w*|modifie\w*|stock\w*|magasin|ne pas|pas encore) ")
_FUTURE = re.compile(r" (?:demain|apres demain|la semaine prochaine|bientot|vais|veux savoir) ")


def _is_statement(text):
    p = _plain(text)
    return not (text or '').strip().endswith('?') and not _ASKING.search(p) and not _OTHER.search(p)


# --------------------------------------------------------------------------------------------------------------
# Activités et récoltes
# --------------------------------------------------------------------------------------------------------------
_ACTIVITIES = (
    (r"arros\w*", 'Arrosage'), (r"irrigu\w*|irrigation", 'Irrigation'), (r"desherb\w*|sarcl\w*|binage|biner", 'Désherbage'),
    (r"labour\w*", 'Labour'), (r"repiqu\w*", 'Repiquage'), (r"semis|seme|semee?s", 'Semis'), (r"buttage|butte\w*", 'Buttage'),
    (r"traitement|traite\w*|pulveris\w*", 'Traitement'), (r"fertilis\w*", 'Fertilisation'),
)
_SPREAD = re.compile(r" (?:mis|met|mettre|epandu|epandre|applique\w*|apporte\w*) .*(?:engrais|uree|fumier|compost|npk)\w* ")
# Au singulier seulement : « crée DES activités » demande un programme complet, un autre outil
_ADD_ACTIVITY = re.compile(r" (?:ajoute[rz]?|enregistre[rz]?|note[rz]?|cree[rz]?|saisir|mettre) (?:moi )?(?:une |un |l |la )?"
                           r"(?:nouvelle |nouveau )?(?:activite|travail) ")
# Consulter n'est pas enregistrer (« mes dernières dépenses »)
_LOOKING = re.compile(r" (?:mes|dernieres?|derniers?|total\w*|liste|montre\w*|voir|affiche\w*|analyse\w*|reduire|baisse\w*|augment\w*) ")
_PAID = re.compile(r" (?:paye\w*|achete\w*|achat\w*|depens\w*|regle) ")
_HARVESTED = re.compile(r" (?:j ai recolte\w*|on a recolte\w*|recolte|recoltee?s?|cueilli\w*|ramasse\w*) ")


def _mentioned_crop(user, text):
    """Nom de la culture de la personne citée dans la phrase (« tomates » désigne « Tomate Maraîchère »)."""
    from apps.agriculture.models import Crop
    p = _plain(text)
    found = []
    for crop in Crop.objects.filter(user=user).order_by('-created_at'):
        words = [w for w in _plain(f"{crop.name} {crop.crop_type or ''}").split() if len(w) >= 3]
        if words and re.search(rf" {re.escape(words[0].rstrip('s'))}s? ", p):
            found.append(crop.name)
    if not found:
        return None
    # Plusieurs cultures du même nom : on laisse l'assistant demander laquelle
    return found[0] if len(set(found)) == 1 else _plain(found[0]).split()[0]


def _names_a_crop(text):
    from .knowledge import retrieve
    return bool(retrieve(text).guides)


def _said_date(text):
    p, today = _plain(text), timezone.localdate()
    if ' avant hier ' in p:
        return (today - datetime.timedelta(days=2)).isoformat()
    if ' hier ' in p:
        return (today - datetime.timedelta(days=1)).isoformat()
    return today.isoformat()


_ADD_CROP = re.compile(r" (?:ajoute[rz]?|cree[rz]?|enregistre[rz]?) (?:moi )?(?:une |la |ma )?(?:nouvelle )?culture ")
_CROP_NAME = re.compile(r"(?i)\bculture\s+(?:de\s+la\s+|de\s+l['’]\s*|de\s+|du\s+|des\s+|d['’]\s*|en\s+)(.{2,60}?)\s*[.!?]*$")


def farm_task(user, text):
    """``(outil, champs)`` pour ajouter une culture ou noter un travail ou une récolte, sinon ``None``."""
    if not _is_statement(text):
        return None
    p = _plain(text)
    if _ADD_CROP.search(p):  # « ajoute une culture de mil » : compris sans modèle de langage
        named = _CROP_NAME.search(text.strip())
        if not named:
            return 'create_crop', {}
        name = named.group(1).strip()
        if len(name.split()) <= 3:
            return 'create_crop', {'name': name[:1].upper() + name[1:]}
        # phrase plus longue (surface, date…) : le modèle la détaille
        return None
    if _FUTURE.search(p) or _PAID.search(p):  # un paiement est une dépense, pas une activité
        return None
    from .dialogue import _numbers
    numbers = _numbers(text)

    if _HARVESTED.search(p) and (numbers['quantity'] or ' ai recolte' in p):
        params = {'date': _said_date(text)}
        if numbers['quantity']:
            params.update(quantity=numbers['quantity'], unit=numbers['unit'])
        crop = _mentioned_crop(user, text)
        if crop:
            params['crop'] = crop
        return 'record_harvest', params

    kind = next((label for pattern, label in _ACTIVITIES if re.search(rf" (?:{pattern}) ", p)), None)
    if _SPREAD.search(p):
        kind = 'Fertilisation'
    if not kind and not _ADD_ACTIVITY.search(p):
        return None
    params = {}
    if kind:
        params.update(activity_type=kind, date=_said_date(text))
    crop = _mentioned_crop(user, text)
    if crop:
        params['crop'] = crop
    elif not re.search(r" (?:j ai|on a|nous avons|ajoute\w*|enregistre\w*|note\w*) ", p) and _names_a_crop(text):
        return None  # « arrosage gombo » sans culture de gombo : c'est une demande de conseil, pas un travail à noter
    cost = numbers['money'] or next((n for n in numbers['bare'] if n >= 100), None)
    if cost:
        params['cost'] = cost
    return 'create_activity', params


# --------------------------------------------------------------------------------------------------------------
# Dépenses et ventes
# --------------------------------------------------------------------------------------------------------------
_COST_NOUNS = re.compile(
    r" (?:engrais|uree|npk|fumier|compost|semences?|graines?|plants?|ouvriers?|main d oeuvre|journaliers?|transport|"
    r"carburant|gasoil|gazoil|essence|pesticides?|insecticides?|produits? phyto|location|tracteur|pompe|arrosoir|"
    r"sacs? vides?|electricite|facture) ")
_EXPENSE_WORDS = re.compile(r" (?:paye\w*|achete\w*|achat|depense\w*|depens\w*|regle) ")
_NOISE = re.compile(
    r"(?i)\b(?:j['’]ai|je viens de|on a|nous avons|enregistre[rz]?|ajoute[rz]?|note[rz]?|une|nouvelle|d[ée]pens[ée]\w*|"
    r"pay[ée]\w*|achet[ée]\w*|r[ée]gl[ée]\w*|fcfa|cfa|francs?|mille|aujourd['’]hui|hier|ce matin|ce soir|moi|à|pour|de)\b")


def expense(text, user):
    """Brouillon de dépense à partir de quelques mots (« engrais 5000 », « payé les ouvriers 15000 »), sinon ``None``."""
    p = _plain(text)
    if not _is_statement(text) or _LOOKING.search(p) or _SPREAD.search(p) or re.search(r" (?:vendu\w*|vente|recu|prix) ", p):
        return None
    paid, noun = _EXPENSE_WORDS.search(p), _COST_NOUNS.search(p)
    if not paid and not noun:
        return None
    from . import dialogue
    numbers = dialogue._numbers(text)
    amount = numbers['money'] or next((n for n in numbers['bare'] if n >= 100), None)
    ordered = re.search(r" (?:j ai (?:paye|achete|depense|regle)\w*|(?:enregistre|ajoute|note)[a-z]* (?:une )?depense) ", p)
    if not amount and not ordered:  # « engrais » seul n'est pas une dépense
        return None
    label = re.sub(r"\d[\d\s.,]*", ' ', _NOISE.sub(' ', text))
    label = re.sub(r"(?i)^\W*(?:(?:les|le|la|des|du|mes|mon|ma)\s+|[ld]['’]\s*)+", '', re.sub(r'\s{2,}', ' ', label).strip())
    label = label.strip(" .,;:!?-'’")
    fragments = {'amount': amount}
    if len(label) >= 3:
        fragments['description'] = label[:1].upper() + label[1:]
    return dialogue._new_draft('record_expense', fragments)


def sale(text, user):
    """Brouillon de vente (« vendu 50 kilos d'oignon 400 »), sinon ``None``."""
    p = _plain(text)
    if not _is_statement(text) or _LOOKING.search(p) or not re.search(r" (?:vendu\w*|j ai fait une vente|vente de) ", p):
        return None
    from . import dialogue
    numbers = dialogue._numbers(text)
    product, candidates = dialogue.extract_product(text, user)
    quantity, unit_price, total = numbers['quantity'], numbers['unit_price'], numbers['total_price']
    if quantity and not unit_price and not total and len(numbers['bare']) == 1:
        value = numbers['bare'][0]
        # Un petit nombre est un prix à l'unité, un gros est le total ; la personne le vérifie avant de confirmer
        unit_price, total = (value, None) if value <= 5000 else (None, value)
    draft = dialogue._new_draft('record_sale', {
        'product': product, 'quantity': quantity, 'unit': numbers['unit'], 'unit_price': unit_price, 'total_price': total,
    })
    draft['candidates'] = candidates
    return draft


_CORRECTION = re.compile(r"^ (?:non (?:en fait |plutot |c est |c etait )?|en fait |plutot )(\d[\d ]*?)(?: f| fcfa| francs?)? $")


def corrected_expense(text, pending, user):
    """
    « non en fait 6000 » après une proposition de dépense : nouvelle proposition avec le bon montant (rien n'est écrit
    avant le « oui »). Sans cela, le « oui » suivant enregistrait l'ancien montant.
    """
    data = pending.action_data or {}
    match = _CORRECTION.match(_plain(text))
    if not match or data.get('action_type') != 'record_expense':
        return None
    amount = float(match.group(1).replace(' ', ''))
    if amount <= 0:
        return None
    from .actions import _expense_intent
    return _expense_intent(amount, (data.get('parameters') or {}).get('description', ''), user)


# --------------------------------------------------------------------------------------------------------------
# Réponses directes
# --------------------------------------------------------------------------------------------------------------
# « prix de l'oignon », « l'oignon c'est combien », « je vends mon arachide à combien », « le kilo de piment »…
_PRICE_QUESTION = re.compile(
    r" (?:prix|pri|cours (?:du|de|des|d)|a combien|combien (?:se )?(?:vend\w*|coute\w*|vaut)|c est combien|combien (?:le|la|les|l)"
    r"|(?:le |un )?(?:kilo|kg|sac) (?:de|d|du)|je vends? .*combien|combien .*(?:au marche|le kilo)) ")
_WHERE_TO_SELL = re.compile(r" (?:ou (?:est ce que )?(?:je |on )?(?:peux |puis je |vais |dois )?(?:vendre|vends)|ou vendre|meilleur marche) ")
# Ces questions portent sur les enregistrements de la personne ou sur la culture, pas sur le prix du marché
_NOT_PRICE = re.compile(
    r" (?:ai vendu|ai je vendu|j ai (?:paye|achete|depense|gagne|recolte)\w*|reste|stock\w*|solde|depens\w*|gagn\w*|benefice|"
    r"marge|mes ventes|perdu\w*|pourri\w*|arros\w*|maladie\w*|semer|semis|recolter|engrais|dose|traiter|jours|eau|plants?) ")
STALE_PRICE_DAYS = 45


def _asked_market(plain):
    """Ville de marché citée dans la question (« prix du mil à Kaolack »)."""
    from apps.markets.models import Market
    for market in Market.objects.all():
        town = _plain(re.sub(r"(?i)^march[ée]\s+(?:d['’]\s*)?", '', market.name)).strip()
        if len(town) >= 4 and f" {town} " in plain:
            return town, market.name
    return None


def _price_rows(product, market_name=None, best=False):
    """Dernier prix connu par marché (relevés officiels d'abord)."""
    from apps.markets.models import Price
    prices = Price.objects.filter(product=product).select_related('market')
    official = prices.filter(source='wfp')
    base = official if official.exists() else prices
    if market_name:
        base = base.filter(market__name=market_name)
    latest = {}
    for price in base.order_by('-date')[:600]:
        latest.setdefault(price.market.name, price)
    rows = list(latest.values())
    if best:
        rows.sort(key=lambda r: r.price, reverse=True)
    return rows


def _row_line(row):
    kind = 'relevé officiel' if row.source == 'wfp' else 'estimation'
    return f"- {row.market.name} : **{float(row.price):.0f} FCFA le kilo** ({kind}, {row.date.strftime('%d/%m/%Y')})"


_SPELLINGS = {'onion': 'oignon', 'ognon': 'oignon', 'onyon': 'oignon', 'tomat': 'tomate'}
# Débuts de nos réponses sur les prix : « et la tomate ? » juste après est encore une question de prix
_PRICE_REPLY = re.compile(r"^(?:Prix de : |Où vendre : |Je n'ai pas de prix pour )")


def _products_in(plain):
    from apps.markets.models import Product
    return [x for x in Product.objects.all() if re.search(rf" {re.escape(_plain(x.name).split()[0])}s? ", plain)]


def price_answer(query, user, previous=None):
    """
    Prix du marché tiré de la base, ou ``None`` si la question ne porte pas sur un prix.
    ``previous`` : la réponse précédente de la conversation.
    """
    p = _plain(query)
    for wrong, right in _SPELLINGS.items():
        p = p.replace(f" {wrong} ", f" {right} ")
    follow_up = bool(previous and _PRICE_REPLY.match(previous) and p.startswith(' et ') and len(p.split()) <= 6)
    where = bool(_WHERE_TO_SELL.search(p))
    if not follow_up and not where and (not _PRICE_QUESTION.search(p) or _NOT_PRICE.search(p)):
        return None
    products = _products_in(p)
    if follow_up and not products:
        if not _asked_market(p):
            return None
        products = _products_in(_plain(previous.split('\n')[0]))  # « et à Kaolack ? » : même produit
    suggestions = ["Prix de l'oignon", 'Prix de la tomate', 'Prix du mil']
    if not products:
        if re.search(r" (?:prix|cours) ", p) or where:
            return {'answer': "De quel produit voulez-vous le prix ? Dites par exemple « prix de l'oignon ».",
                    'origin': 'general', 'sources': [], 'suggestions': suggestions}
        return None
    product = products[0]
    asked = _asked_market(p)
    rows, intro = [], f"Prix de : {product.name}"
    if where:
        rows = _price_rows(product, best=True)
        recent = max((r.date for r in rows), default=None)
        if recent:  # on ne compare que des relevés proches dans le temps
            rows = [r for r in rows if (recent - r.date).days <= STALE_PRICE_DAYS]
        intro = f"Où vendre : {product.name}. Les marchés où le prix est le plus haut"
    elif asked:
        rows = _price_rows(product, market_name=asked[1])
        if not rows:
            intro = f"Je n'ai pas de prix pour {product.name} à {asked[0].title()}. Voici d'autres marchés"
    if not rows:
        home = _plain((getattr(user, 'location', '') or '').split(',')[0]).strip()
        rows = _price_rows(product)
        rows.sort(key=lambda r: r.date, reverse=True)
        rows.sort(key=lambda r: not (home and home in _plain(r.market.name)))  # le marché de la personne d'abord
    if not rows:
        return {'answer': f"Je n'ai pas encore de prix pour : {product.name}. Demandez au marché près de chez vous.",
                'origin': 'general', 'sources': [], 'suggestions': suggestions}
    shown = rows[:3]
    lines = [intro + ' :'] + [_row_line(r) for r in shown]
    age = (timezone.localdate() - max(r.date for r in shown)).days
    if age > STALE_PRICE_DAYS:
        lines.append(f"\n⚠️ Attention : ces prix ont environ {round(age / 30)} mois. Vérifiez au marché avant de vendre.")
    return {'answer': "\n".join(lines), 'origin': 'database', 'sources': [],
            'suggestions': ["J'ai fait une vente", 'Où vendre ' + _plain(product.name).split()[0] + ' ?']}


def _harvest_answer(query, user):
    p = _plain(query)
    if not re.search(r" (?:quand|quel jour|quelle date|dans combien) .*recolt", p) or not re.search(r" (?:je|mes|mon|ma|j) ", p):
        return None
    from apps.agriculture.models import Crop
    crops = list(Crop.objects.filter(user=user, status='active').order_by('expected_harvest_date'))
    named = _mentioned_crop(user, query)
    if named:
        crops = [c for c in crops if _plain(named).split()[0].rstrip('s') in _plain(c.name)]
    elif re.search(r" (?:recolte\w*) (?:le|la|les|du|des) \w+", p):
        return None  # une culture qu'elle n'a pas : réponse générale
    if not crops:
        return None
    today, lines = timezone.localdate(), []
    for crop in crops[:5]:
        days = (crop.expected_harvest_date - today).days
        when = "c'est aujourd'hui" if days == 0 else (f"dans {days} jours" if days > 0 else "c'est le moment, la date est passée")
        lines.append(f"- {crop.name} : **{crop.expected_harvest_date.strftime('%d/%m/%Y')}**, {when}.")
    return {'answer': "Vos récoltes prévues :\n" + "\n".join(lines), 'origin': 'database', 'sources': [],
            'suggestions': ["J'ai récolté", 'Quelles sont mes cultures ?']}


def direct_answer(query, user):
    """Réponse tirée des données (prix, dates de récolte), ou ``None`` : la question suit le circuit normal."""
    return price_answer(query, user) or _harvest_answer(query, user)


_OFF_TOPIC = re.compile(
    r" (?:coupe du monde|foot|football|match|basket|lutte avec|pizza|gateau|cuisine\w*|chanson\w*|musique|film\w*|serie|"
    r"president\w*|election\w*|politique|blague\w*|poeme\w*|horoscope|devoir de maths|code informatique|recettes? de|"
    r"une recette|thieb\w*|capitale|donne moi de l argent|prete moi) ")


def off_topic(query):
    """Question sans rapport avec la ferme : on le dit simplement, au lieu de répondre à côté (un bilan, une fiche…)."""
    if not _OFF_TOPIC.search(_plain(query)):
        return None
    return {'text': "Je ne parle que de votre ferme : cultures, travaux, argent, stock, prix et météo. "
                    "Que voulez-vous savoir ?",
            'suggestions': ['Quelles sont mes cultures ?', 'Quel est mon solde ?', 'Quel temps fait-il ?']}
