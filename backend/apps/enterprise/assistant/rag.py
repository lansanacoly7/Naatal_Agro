"""
Recherche documentaire (RAG) de l'assistant web.

Deux fonds :
- les fiches techniques agronomiques de Naatal Agro (avec leurs sources publiées) ;
- les documents importés par l'exploitation (factures, contrats, analyses de sol…), visibles d'elle seule.

Les textes sont découpés en passages, puis classés avec BM25 (la méthode des moteurs de recherche classiques), sans
accent ni pluriel pour que « semences », « Semence » et « semence » se retrouvent. Aucun service extérieur n'est
nécessaire : la recherche fonctionne même quand le modèle de langage est indisponible.
"""
import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field

from apps.agriculture.models import AgronomicGuide

CHUNK_CHARS = 800
K1, B = 1.5, 0.75
CROP_BONUS = 6.0          # la question nomme la culture de la fiche
MIN_GUIDE_SCORE = 2.5
MIN_DOCUMENT_SCORE = 1.0

STOPWORDS = frozenset("""
a ai au aux avec ce ces cet cette comment combien dans de des du elle en est et eu il ils je la le les leur leurs lui
ma mais me mes moi mon ne nos notre nous on ou par pas pour qu que quel quelle quels quelles qui quoi sa se ses si son
sont sur ta te tes toi ton tu un une vos votre vous y d l j c s n m t donne dis moi fais faire peux peut faut dois doit
ferme exploitation naatal bonjour merci svp plus moins tres bien tout tous toute toutes etre avoir
""".split())

# Mots de la question -> mots employés dans les fiches
SYNONYMS = {
    'engrais': 'fertilisation fumure npk uree',
    'fertiliser': 'fertilisation fumure engrais',
    'arroser': 'eau irrigation arrosage',
    'arrosage': 'eau irrigation',
    'irrigation': 'eau arrosage',
    'maladie': 'ravageur traitement',
    'insecte': 'ravageur maladie traitement',
    'parasite': 'ravageur maladie',
    'chenille': 'ravageur',
    'planter': 'semis calendrier repiquage',
    'semer': 'semis calendrier',
    'quand': 'calendrier periode',
    'recolter': 'recolte maturite',
    'rendement': 'rendement tonne hectare',
    'sol': 'terre preparation',
    'variete': 'variete cycle',
}

GUIDE_FIELDS = (
    ('summary', 'Présentation'),
    ('zones', 'Zones de culture'),
    ('calendar', 'Calendrier'),
    ('soil_and_sowing', 'Sol et semis'),
    ('water_needs', "Besoins en eau"),
    ('fertilization', 'Fertilisation'),
    ('pests_diseases', 'Ravageurs et maladies'),
    ('varieties', 'Variétés'),
    ('harvest', 'Récolte'),
    ('yield_info', 'Rendement'),
    ('limitations', 'Limites de la fiche'),
)
_MARKER = re.compile(r'\s*\[(\d+)\]')


def plain(text):
    """Minuscules sans accent."""
    decomposed = unicodedata.normalize('NFD', str(text or '').lower().replace('œ', 'oe'))
    return ''.join(ch for ch in decomposed if unicodedata.category(ch) != 'Mn')


def _stem(word):
    return word[:-1] if len(word) > 3 and word[-1] in 'sx' else word


def tokenize(text):
    return [_stem(w) for w in re.findall(r'[a-z0-9]+', plain(text)) if w not in STOPWORDS and len(w) > 1]


@dataclass
class Passage:
    key: str
    kind: str                 # 'fiche' ou 'document'
    title: str
    text: str
    publisher: str = ''
    url: str = ''
    crop_keys: frozenset = frozenset()
    tokens: list = field(default_factory=list)


def split_text(text, size=CHUNK_CHARS):
    """Découpe en passages d'environ ``size`` caractères, aux fins de ligne ou de phrase."""
    pieces = [p.strip() for p in re.split(r'\n+|(?<=[.!?;])\s+', text or '') if p.strip()]
    chunks, current = [], ''
    for piece in pieces:
        while len(piece) > size:
            if current:
                chunks.append(current)
                current = ''
            chunks.append(piece[:size])
            piece = piece[size:]
        if current and len(current) + len(piece) + 1 > size:
            chunks.append(current)
            current = piece
        else:
            current = f"{current}\n{piece}" if current else piece
    if current:
        chunks.append(current)
    return chunks


def _guide_field(guide, name):
    value = getattr(guide, name)
    if name == 'pests_diseases' and isinstance(value, list):
        return '\n'.join(f"{i.get('name', '')} : {i.get('advice', '')}" for i in value if isinstance(i, dict))
    if name == 'varieties' and isinstance(value, list):
        return '\n'.join(
            ' ; '.join(str(v[k]) for k in ('name', 'cycle', 'season', 'characteristics', 'yield_potential') if v.get(k))
            for v in value if isinstance(v, dict))
    text = (value or '').strip()
    if name == 'calendar' and guide.cycle_days_min and guide.cycle_days_max:
        text = f"Cycle de {guide.cycle_days_min} à {guide.cycle_days_max} jours. {text}".strip()
    return text


def crop_keys(guide):
    """Les mots qui désignent la culture d'une fiche (nom sans la parenthèse, premier mot, autres noms)."""
    names = [re.sub(r'\(.*?\)', '', guide.name), *(guide.aliases or [])]
    keys = set()
    for name in names:
        words = tokenize(name)
        if words:
            keys.add(' '.join(words))
            if len(words[0]) > 2:
                keys.add(words[0])
    return frozenset(keys)


def guide_passages():
    passages = []
    for guide in AgronomicGuide.objects.all():
        keys = crop_keys(guide)
        sources = guide.sources or []
        for name, label in GUIDE_FIELDS:
            text = _guide_field(guide, name)
            if not text:
                continue
            cited = [int(n) for n in _MARKER.findall(text)]
            index = cited[0] - 1 if cited and 0 < cited[0] <= len(sources) else 0
            source = sources[index] if sources else {}
            text = _MARKER.sub('', text)
            for number, chunk in enumerate(split_text(text)):
                title = f"Fiche {guide.name} — {label}"
                passages.append(Passage(
                    key=f"fiche:{guide.slug}:{name}:{number}", kind='fiche', title=title, text=chunk,
                    publisher=' '.join(str(x) for x in (source.get('publisher'), source.get('year')) if x),
                    url=source.get('url', ''), crop_keys=keys,
                    tokens=tokenize(f"{title} {title} {' '.join(guide.aliases or [])} {chunk}")))
    return passages


def document_passages(farm):
    passages = []
    for doc in farm.documents.all():
        label = doc.get_kind_display()
        for number, chunk in enumerate(split_text(doc.text)):
            passages.append(Passage(
                key=f"document:{doc.id}:{number}", kind='document', title=f"{label} « {doc.title} »", text=chunk,
                tokens=tokenize(f"{label} {doc.title} {doc.title} {chunk}")))
    return passages


def rank(passages, query_tokens):
    """Score BM25 de chaque passage pour les mots de la question."""
    if not passages or not query_tokens:
        return []
    average = sum(len(p.tokens) for p in passages) / len(passages) or 1
    counts = [Counter(p.tokens) for p in passages]
    frequency = Counter(t for c in counts for t in set(c) if t in query_tokens)
    scored = []
    for passage, count in zip(passages, counts):
        score = 0.0
        for token, weight in query_tokens.items():
            tf = count.get(token, 0)
            if not tf:
                continue
            idf = math.log(1 + (len(passages) - frequency[token] + 0.5) / (frequency[token] + 0.5))
            score += weight * idf * tf * (K1 + 1) / (tf + K1 * (1 - B + B * len(passage.tokens) / average))
        if score > 0:
            scored.append((score, passage))
    return scored


def search(farm, query, limit=5):
    """Les passages les plus utiles pour ``query``, documents de l'exploitation et fiches confondus."""
    words = tokenize(query)
    weights = {w: 1.0 for w in words}
    for word in re.findall(r'[a-z]+', plain(query)):
        for extra in tokenize(SYNONYMS.get(word) or SYNONYMS.get(_stem(word), '')):
            weights.setdefault(extra, 0.5)
    if not weights:
        return []

    found = [(s, p) for s, p in rank(document_passages(farm), weights) if s >= MIN_DOCUMENT_SCORE]

    # Les fiches ne répondent qu'aux questions agronomiques : une culture nommée, ou un sujet de la table ci-dessus
    padded = f" {' '.join(words)} "
    guides = guide_passages()
    named = {k for p in guides for k in p.crop_keys if f" {k} " in padded}
    agronomic = any(_stem(w) in {_stem(k) for k in SYNONYMS if k != 'quand'} for w in words)
    if named or agronomic:
        for score, passage in rank(guides, weights):
            if named:
                if not passage.crop_keys & named:
                    continue
                score += CROP_BONUS
            if score >= MIN_GUIDE_SCORE:
                found.append((score, passage))

    found.sort(key=lambda item: item[0], reverse=True)
    return [p for _, p in found[:limit]]
