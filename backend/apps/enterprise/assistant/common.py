"""Lecture des valeurs écrites par le modèle (noms, montants, dates) : rien n'est accepté sans vérification."""
import datetime
import re
from decimal import Decimal, InvalidOperation

from .rag import plain


class ArgError(Exception):
    """Valeur absente, illisible ou ambiguë. Le message est destiné au modèle puis à l'utilisateur."""


def text(args, key, label=None, max_length=200):
    value = args.get(key)
    value = '' if value is None else str(value).strip()[:max_length]
    if not value and label:
        raise ArgError(f"Il manque : {label}.")
    return value


def number(args, key, label, required=True):
    """Nombre positif ; « 150 000 », « 150000 FCFA » et 150000 sont acceptés."""
    value = args.get(key)
    if value is None or value == '':
        if required:
            raise ArgError(f"Il manque : {label}.")
        return None
    cleaned = re.sub(r'(?i)f\s?cfa|\s|[  ]', '', str(value)).replace(',', '.')
    try:
        result = Decimal(cleaned)
    except InvalidOperation:
        raise ArgError(f"{label} : « {value} » n'est pas un nombre.")
    if not result.is_finite() or result <= 0:
        raise ArgError(f"{label} doit être supérieur à 0.")
    return result.quantize(Decimal('0.01'))


def date(args, key, default=None, label='La date'):
    value = args.get(key)
    if not value:
        return default
    try:
        return datetime.date.fromisoformat(str(value)[:10])
    except ValueError:
        raise ArgError(f"{label} « {value} » doit être au format AAAA-MM-JJ.")


def choice(args, key, choices, default=None, label=''):
    """Code d'une liste de choix, reconnu par son code ou son libellé (sans tenir compte des accents)."""
    value = args.get(key)
    if value is None or value == '':
        return default
    wanted = plain(value).replace(' ', '_')
    for code, name in choices:
        if wanted in (plain(code), plain(name).replace(' ', '_')):
            return code
    for code, name in choices:
        if wanted in plain(name).replace(' ', '_'):
            return code
    raise ArgError(f"{label or key} : « {value} » inconnu. Valeurs possibles : {', '.join(c for c, _ in choices)}.")


def matches(query, *values):
    """Vrai si tous les mots de ``query`` apparaissent dans les valeurs."""
    haystack = plain(' '.join(str(v) for v in values if v))
    return all(word.rstrip('s') in haystack for word in plain(query).split())


def find_one(queryset, name_field, query, label):
    """L'unique enregistrement désigné par ``query``. Plusieurs candidats : on demande, on ne choisit jamais au hasard."""
    if not query:
        raise ArgError(f"Il manque : {label}.")
    items = list(queryset)
    wanted = plain(query).strip()
    exact = [i for i in items if plain(getattr(i, name_field)).strip() == wanted]
    found = exact or [i for i in items if matches(query, getattr(i, name_field))]
    if len(found) == 1:
        return found[0]
    if not found:
        raise ArgError(f"{label} : rien ne correspond à « {query} ».")
    names = ', '.join(getattr(i, name_field) for i in found[:8])
    more = f" (et {len(found) - 8} autres)" if len(found) > 8 else ''
    raise ArgError(f"{label} : plusieurs correspondent à « {query} » : {names}{more}. Lequel ?")
