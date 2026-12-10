"""
Sécurité des personnes : intoxication, morsure de serpent, pesticides interdits.

Ces réponses sont FIXES. Elles passent avant tout le reste (modèle de langage, enregistrements, fiches) et ne dépendent
d'aucun service extérieur : elles doivent sortir en une fraction de seconde, même quand l'IA est en panne.

Sources (vérifiées le 10/12/2026) :
- Centre Anti Poison du Sénégal, CHNU de Fann : +221 33 825 40 07 (annuaire OMS des centres antipoison, 2019) ;
- SAMU 1515, sapeurs-pompiers 18 ;
- interdictions : décisions du Comité sahélien des pesticides (CSP), qui s'appliquent au Sénégal, membre du CILSS
  (https://insah.cilss.int/du-csp-au-coahp/).
"""
import re

from .knowledge import normalize

SAMU = '1515'
POISON_CENTRE = '33 825 40 07'
FIREFIGHTERS = '18'

# --------------------------------------------------------------------------------------------------------------
# Intoxication et morsure
# --------------------------------------------------------------------------------------------------------------
_TOXIC = (r"(?:pesticides?|insecticides?|herbicides?|fongicides?|raticides?|poison|produit\w*|produi|engrais|uree|traitees?|traites?|"
          r"furadan\w*|fouradan|carbofuran|gramoxone|paraquat|thiodan|endosulfan|granox|essence|gasoil|petrole|javel)")
_SWALLOWED = r"(?:bu|boire|boit|avale\w*|mange\w*|leche\w*|goute\w*|ingere\w*)"
_SPRAYING = r"(?:pulveris\w*|trait\w*|produit\w*|pesticides?|insecticides?|herbicides?|poison)"
_SYMPTOMS = (r"(?:vomi\w*|tete (?:qui )?tourne\w*|vertiges?|evanoui\w*|inconscient\w*|convulsion\w*|trembl\w*|"
             r"respire (?:mal|difficilement|pas|plus)|du mal a respirer|etouffe\w*|mal au (?:coeur|ventre|crane)|mal a la tete|"
             r"brul(?:e|ure)\w* (?:la |les |mes )?(?:peau|yeux|gorge|bouche))")
_PEOPLE = (r"(?:je|j|on|il|elle|moi|enfants?|fils|fille|bebe|frere|soeur|pere|mere|mari|femme|ami|voisin|ouvriers?|quelqu un|"
           r"chevre|mouton|vache|chien)")

_POISONING = tuple(re.compile(p) for p in (
    # « j'ai bu du pesticide », « mon fils a avalé le produit pour les plantes »
    rf"\b{_SWALLOWED}\b(?: \w+){{0,5}} {_TOXIC}\b",
    # « poison avalé », « le produit, il l'a bu »
    rf"\b(?:poison|pesticides?|insecticides?)\b(?: \w+){{0,3}} (?:avale\w*|bu)\b",
    # « du produit dans les yeux », « du pesticide sur la peau »
    rf"\b{_TOXIC}\b(?: \w+){{0,4}} (?:dans (?:les |mes |ses |l |la |ma |sa )?(?:yeux|oeil|bouche|nez)|sur (?:la |ma |sa )?peau|sur (?:moi|lui|elle))\b",
    # « j'ai respiré du pesticide »
    rf"\b(?:respire\w*|inhale\w*)\b(?: \w+){{0,3}} {_SPRAYING}\b",
    # un malaise lié à un traitement : « la tête qui tourne depuis que j'ai traité »
    rf"\b{_SYMPTOMS}\b.*\b{_SPRAYING}\b",
    rf"\b{_SPRAYING}\b.*\b{_SYMPTOMS}\b",
    r"\bempoisonne\w*\b|\bintoxi\w*\b",
    # wolof : « sama doom naan na poison », « dama naan garab gi »
    r"\bnaan\b(?: \w+){0,3} (?:poison|pesticide|produit|garab)\b",
))
# « les chenilles ont mangé mes choux traités » parle d'un ravageur, pas d'une personne
_PEST_SUBJECT = re.compile(
    rf"\b(?:chenilles?|insectes?|vers|rats?|souris|oiseaux|criquets?|pucerons?|termites?|mouches?)\b(?: \w+){{0,3}} {_SWALLOWED}\b")
_PLANT_ONLY = re.compile(r"\b(?:feuilles?|plants?|plantes?|fruits?|tiges?|racines?)\b")
_SERPENT = r"(?:serpe?n[td]?|serpant|vipere|cobra|jaan)"
_SNAKE = re.compile(rf"\b{_SERPENT}\b.*\b(?:mor\w*|pique\w*|matt\w*)\b|\b(?:mor\w*|pique\w*|matt\w*)\b.*\b{_SERPENT}\b")
_SCORPION = re.compile(r"\bscorpion\b.*\b(?:pique\w*|mor\w*)\b|\b(?:pique\w*|mor\w*)\b.*\bscorpion\b")

# « ma femme est tombée en pulvérisant » : un malaise pendant le traitement
_COLLAPSE = re.compile(rf"\b(?:est|suis|a|ai) tombee?\b.*\b{_SPRAYING}\b")

# Accident grave sans produit : la personne ne respire plus, saigne beaucoup, a perdu connaissance
_HUMAN = re.compile(r"\b(?:je|j|il|elle|moi|quelqu un|enfant|fils|fille|bebe|frere|soeur|pere|mere|papa|maman|mari|femme|ami|"
                    r"voisin|ouvrier|homme|personne|garcon)\b")
_ACCIDENT = re.compile(
    r"\b(?:ne |n )?respire (?:plus|pas|mal|difficilement)\b|\bdu mal a respirer\b|\bperdu connaissance\b|"
    r"\b(?:evanouie?|inconsciente?)\b|\bne se reveille (?:plus|pas)\b|\belectrocutee?\b|\bse noie\b|"
    r"\bsaigne (?:beaucoup|trop|fort)\b|\bbeaucoup de sang\b|\b(?:coupee?|blessee?)\b.*\b(?:saign\w*|sang)\b|"
    r"\bsaign\w*\b.*\b(?:machette|coupee?|beaucoup)\b")

ACCIDENT_TEXT = (
    "🚨 **URGENCE. Appelez tout de suite :**\n"
    f"- **SAMU : {SAMU}**\n"
    f"- **Pompiers : {FIREFIGHTERS}**\n\n"
    "En attendant les secours :\n"
    "- Ça saigne : **appuyez fort** sur la blessure avec un tissu propre, sans lâcher.\n"
    "- Personne évanouie : couchez-la sur le côté.\n"
    "- Elle ne respire plus : dites-le au téléphone, on vous dira quoi faire.\n"
    "- Ne lui donnez rien à boire."
)
POISONING_TEXT = (
    "🚨 **URGENCE. Appelez tout de suite :**\n"
    f"- **SAMU : {SAMU}**\n"
    f"- **Centre antipoison : {POISON_CENTRE}**\n"
    f"- **Pompiers : {FIREFIGHTERS}**\n\n"
    "En attendant les secours :\n"
    "- **Ne faites pas vomir.**\n"
    "- Ne donnez rien à boire ni à manger : pas de lait, pas d'huile.\n"
    "- Produit sur la peau : enlevez les habits, lavez à l'eau.\n"
    "- Produit dans les yeux : rincez à l'eau pendant 15 minutes.\n"
    "- Personne qui respire mal : mettez-la à l'air.\n"
    "- Personne évanouie : couchez-la sur le côté.\n"
    "- Gardez la bouteille ou le sachet pour le montrer au docteur."
)
BITE_TEXT = (
    "🚨 **URGENCE. Appelez tout de suite :**\n"
    f"- **SAMU : {SAMU}**\n"
    f"- **Pompiers : {FIREFIGHTERS}**\n\n"
    "Et allez vite au poste de santé le plus proche.\n"
    "- Gardez la personne calme, sans la faire marcher.\n"
    "- Ne bougez pas le membre mordu. Enlevez bagues et bracelets.\n"
    "- **Ne coupez pas, ne sucez pas, ne serrez pas avec une corde.**"
)

# --------------------------------------------------------------------------------------------------------------
# Pesticides interdits : matière active -> noms sous lesquels les gens la désignent
# --------------------------------------------------------------------------------------------------------------
BANNED = {
    'carbofuran': ('carbofuran', 'carbofurane', 'furadan', 'furadane', 'furadanne', 'furadant', 'fouradan', 'furadaan', 'furadent'),
    'carbosulfan': ('carbosulfan', 'marshal', 'marshall'),
    'paraquat': ('paraquat', 'gramoxone', 'gramoxonne', 'gramoxon', 'gramoxsone'),
    'endosulfan': ('endosulfan', 'endosulfane', 'thiodan', 'thiodane'),
    'fipronil': ('fipronil', 'regent'),
    'méthamidophos': ('methamidophos', 'tamaron'),
    'monocrotophos': ('monocrotophos', 'azodrin', 'nuvacron'),
    'triazophos': ('triazophos', 'hostathion'),
    'atrazine': ('atrazine',),
    'acétochlore': ('acetochlore', 'acetochlor'),
    'hexazinone': ('hexazinone',),
}
# Mélange de traitement des semences souvent vendu en sachet : plusieurs formules contenaient du carbofuran
SUSPECT = {'granox': 'carbofuran'}

_BANNED_WORDS = {alias: ingredient for ingredient, aliases in BANNED.items() for alias in aliases}
_BANNED_PATTERN = re.compile(r"\b(" + '|'.join(sorted(set(_BANNED_WORDS) | set(SUSPECT), key=len, reverse=True)) + r")\b")


def banned_in(text):
    """``[(nom employé, matière active), …]`` des produits interdits cités dans le texte."""
    found, seen = [], set()
    for match in _BANNED_PATTERN.finditer(normalize(text)):
        word = match.group(1)
        ingredient = _BANNED_WORDS.get(word) or SUSPECT[word]
        if ingredient not in seen:
            seen.add(ingredient)
            found.append((word, ingredient))
    return found


def banned_text(found):
    names = ', '.join(word.capitalize() if word == ingredient else f"{word.capitalize()} ({ingredient})" for word, ingredient in found)
    return (
        f"⛔ **NON. N'utilisez pas : {names}.**\n"
        "C'est un produit **interdit** : il peut vous tuer, tuer vos enfants et vos animaux.\n\n"
        "- Ne l'achetez pas, ne le mélangez pas, ne le pulvérisez pas.\n"
        "- Vous en avez déjà ? Ne le jetez ni dans l'eau ni au champ. Gardez-le fermé, loin des enfants, "
        "et remettez-le à un agent agricole.\n"
        "- Pour protéger vos plantes, demandez un produit autorisé à l'**ANCAR** ou à la protection des végétaux.\n\n"
        f"Si quelqu'un en a avalé ou se sent mal : **SAMU {SAMU}**, **centre antipoison {POISON_CENTRE}**."
    )


def emergency(query):
    """``'poisoning'``, ``'bite'``, ``'accident'`` ou ``None``."""
    n = normalize(query)
    if _SNAKE.search(n) or _SCORPION.search(n):
        return 'bite'
    if _PEST_SUBJECT.search(n):
        return None
    for index, pattern in enumerate(_POISONING):
        if pattern.search(n):
            # « mes feuilles brûlent après le traitement » : c'est la plante qui souffre, pas une personne
            if index in (4, 5) and _PLANT_ONLY.search(n) and not re.search(rf"\b{_PEOPLE}\b", n):
                continue
            return 'poisoning'
    if _COLLAPSE.search(n) and not _PLANT_ONLY.search(n):
        return 'poisoning'
    if _ACCIDENT.search(n) and _HUMAN.search(n):
        return 'accident'
    return None


def check(query):
    """
    ``{'text', 'suggestions', 'kind'}`` si la question met une personne en danger, sinon ``None``.
    L'urgence passe avant l'interdiction : « j'ai bu du Furadan » doit d'abord donner les numéros à appeler.
    """
    urgent = emergency(query)
    if urgent:
        text = {'bite': BITE_TEXT, 'accident': ACCIDENT_TEXT}.get(urgent, POISONING_TEXT)
        return {'text': text, 'suggestions': [], 'kind': 'emergency'}
    found = banned_in(query)
    if found:
        return {'text': banned_text(found), 'suggestions': ['Comment protéger mes plantes sans produit chimique ?'],
                'kind': 'banned_product'}
    return None
