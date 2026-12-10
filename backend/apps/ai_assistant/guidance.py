"""
Réponses honnêtes aux questions pour lesquelles Naatal IA n'a rien de vérifié.

Sans cela, ces questions partaient au modèle de langage, qui comblait le vide en inventant (« 30 % de poulpe » pour des
poulets, des doses d'engrais pour une culture sans fiche, du wolof incompréhensible). Ici la réponse est fixe : elle dit
ce que l'on sait, ce que l'on ne sait pas, et à qui demander.
"""
import re

from django.conf import settings

from .knowledge import detect_topics, normalize, retrieve

_ANIMALS = re.compile(
    r"\b(?:poulets?|poules?|poussins?|coqs?|pintades?|canards?|pigeons?|chevres?|boucs?|moutons?|brebis|beliers?|vaches?|"
    r"boeufs?|veaux?|taureaux?|chevaux|cheval|anes?|porcs?|cochons?|lapins?|poissons?|abeilles?|betail|elevage|elever|"
    r"troupeau|animaux|animal|chiens?|chats?)\b")
# « fumier de poulet pour mes tomates » ou « les oiseaux mangent mon sorgho » sont des questions de culture
_CROP_CONTEXT = re.compile(r"\b(?:fumier|engrais|compost|fiente|dechets|attaquent|mangent|degats|proteger|champ)\b")

_SYMPTOM = re.compile(
    r"\b(?:malade|maladie sur|pas bon|pas bien|va pas|ne va pas|meurt|meurent|mort|morts|fane\w*|flet\w*|seche|sechent|jauni\w*|"
    r"jaunes?|taches?|trous?|pourri\w*|roulent|enroule\w*|tombent|pousse(?:nt)? pas|ne pousse\w*|noircit|noircissent|brule\w*)\b")
_PLANT = re.compile(r"\b(?:feuilles?|plants?|plantes?|fruits?|tiges?|racines?|champ|culture|cultures|recolte|legumes?|arbres?)\b")

_CULTIVATE = re.compile(r"\b(?:cultiver|culture (?:du|de|des|d)|planter|semer|faire pousser|engrais pour|dose|arroser)\b")
# La culture doit être nommée (« planter des fraises ») : « que planter maintenant ? » n'en désigne aucune
_NAMED = re.compile(r"\b(?:cultiver|culture|planter|semer|faire pousser|pour|arroser) (?:du|de la|de l|des|les|le|la|l|mon|ma|mes|un|une|de|d) (\w+)")
_NOT_A_CROP = frozenset(
    "champ champs terre sol culture cultures graine graines semence semences semis plant plants plante plantes legume "
    "legumes fruit fruits eau engrais produit parcelle jardin pepiniere saison moment mois annee maison argent vente "
    "marche recolte arbre arbres fumier compost".split())

_WHO = re.compile(r"^(?:tu es qui|qui es tu|c est qui|tu es quoi|comment tu t appelles|ton nom|qui t a cree|c est quoi naatal(?: ia)?)\b")
_HELP = re.compile(r"^(?:aide moi|aide|aidez moi|help|que (?:sais|peux) tu faire|qu est ce que tu (?:sais|peux) faire|"
                   r"tu peux faire quoi|comment ca marche)$")
_UPSET = re.compile(r"\btu es (?:nul|bete|idiot|inutile)\b|\bca sert a rien\b")
_SAD = re.compile(r"\bje (?:suis|me sens) (?:triste|decourage\w*|fatigue\w*|desespere\w*)\b")

# Réponses courtes à une question de l'assistant : elles continuent la conversation
_SHORT_REPLIES = frozenset('oui non ok daccord pourquoi comment et alors encore continue'.split())

MENU = ['Mes cultures', 'Quel est mon solde ?', 'Quel temps fait-il ?']
CAN_DO = ("Je peux vous aider pour :\n- 🌱 vos cultures (semis, engrais, eau, maladies)\n- 💰 votre argent et vos ventes\n"
          "- 📦 votre stock\n- 🏷️ les prix au marché\n- 🌤️ la météo")
PHOTO = "📷 **Envoyez-moi une photo** de la plante, de près."
ASK_EXPERT = "Demandez à un conseiller agricole (ANCAR)."


def _reply(text, suggestions=None):
    return {'answer': text, 'origin': 'general', 'sources': [], 'suggestions': MENU if suggestions is None else suggestions}


def _wolof(query):
    """Le modèle écrit un wolof incompréhensible : on le dit et on propose le français."""
    return _reply(
        "Baal ma 🙏\nJe ne parle pas encore bien le wolof. Je préfère ne pas vous dire une chose fausse.\n\n"
        "Posez la question en français, ou demandez à quelqu'un de vous aider.\n\n" + CAN_DO)


def _symptom(query, retrieval):
    from .services import _shorten
    if not retrieval.guides:
        return _reply(f"Cela peut être une maladie, des insectes, ou un manque d'eau.\n\n{PHOTO}\n\n"
                      "Et dites-moi quelle est la culture.", ['Mes cultures'])
    guide = retrieval.guides[0]
    short_name = re.sub(r'\s*\(.*?\)', '', guide.name)
    pests = [p for p in (guide.pests_diseases or []) if isinstance(p, dict) and p.get('name')]
    lines = [f"{short_name} : je ne peux pas savoir la maladie sans la voir.", '', PHOTO]
    if pests:
        names = ' ; '.join(p['name'] for p in pests[:3])
        lines += ['', f"Les problèmes connus sur cette culture : {_shorten(names, 200)}."]
    lines += ['', ASK_EXPERT]
    return _reply("\n".join(lines), [f'Comment protéger : {short_name.lower()} ?'])


def fixed_answer(query, user=None, history=None, is_wolof=False):
    """``{'answer', 'origin', 'sources', 'suggestions'}`` quand il ne faut pas laisser le modèle répondre, sinon ``None``."""
    n = normalize(query)
    if not n:
        return _reply("Je n'ai pas compris. Redites-le avec des mots simples.")
    if is_wolof and not getattr(settings, 'AI_WOLOF_GENERATION', False):
        return _wolof(query)
    if _WHO.search(n):
        return _reply("Je suis **Naatal IA**, l'assistant de votre ferme.\n\n" + CAN_DO)
    if _HELP.match(n):
        return _reply(CAN_DO)
    if _UPSET.search(n):
        return _reply("Désolé si je vous ai mal répondu. Redites-moi ce que vous cherchez, avec des mots simples.\n\n" + CAN_DO)
    if _SAD.search(n):
        return _reply("Je suis désolé. Le travail de la terre est dur. Parlez-en à une personne proche, "
                      "à votre groupement ou à un agent de santé.\n\nSi c'est un problème sur votre ferme, dites-le-moi.")
    if len(n.split()) == 1 and n not in _SHORT_REPLIES and not retrieve(query).is_agricultural and not detect_topics(n):
        return _reply("Je n'ai pas compris. Que voulez-vous savoir ?\n\n" + CAN_DO)
    if _ANIMALS.search(n) and not _CROP_CONTEXT.search(n) and not retrieve(query).guides:
        return _reply("Je ne connais pas l'élevage ni les maladies des animaux. Je ne veux pas vous donner un mauvais "
                      "conseil.\n\nVoyez un **vétérinaire** ou le service de l'élevage de votre commune.")

    from .services import _retrieve_with_history, unnamed_words
    # Un symptôme ne reprend jamais la culture d'une ancienne question : mieux vaut demander laquelle
    named = retrieve(query)
    if _SYMPTOM.search(n) and (named.guides or _PLANT.search(n)):
        return _symptom(query, named)
    retrieval = _retrieve_with_history(query, history)
    names_a_crop = any(word not in _NOT_A_CROP for word in _NAMED.findall(n))
    if not retrieval.guides and _CULTIVATE.search(n) and names_a_crop and unnamed_words(n):
        return _reply(f"Je n'ai pas de fiche vérifiée pour cette culture. Je préfère ne rien inventer.\n\n{ASK_EXPERT}\n\n"
                      "Je connais par exemple : tomate, oignon, mil, arachide, riz, maïs, niébé.",
                      ['Quand semer le mil ?', "Quel engrais pour l'oignon ?"])
    return None
