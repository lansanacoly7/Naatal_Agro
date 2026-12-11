"""
Droits de l'équipe. Le propriétaire peut tout faire ; les membres selon leur rôle. La « zone » est le premier mot de
l'adresse après ``/api/enterprise/``.
"""
from rest_framework.permissions import SAFE_METHODS, IsAuthenticated

from .models import Farm, FarmMember

EVERYONE = {'preferences'}
# rôle -> (zones interdites même en lecture, zones modifiables ; None = toutes sauf celles du propriétaire)
RULES = {
    'gestionnaire': (set(), None),
    'comptable': ({'assistant'}, {'transactions', 'sales', 'purchases', 'suppliers', 'payroll', 'invoices', 'budget', 'attendance'}),
    'chef_culture': ({'assistant', 'payroll', 'transactions', 'sales', 'reports', 'invoices', 'budget'},
                     {'plots', 'tasks', 'stock', 'equipment', 'maintenance', 'crops', 'attendance'}),
}
OWNER_ONLY = {'team', 'farm'}  # écriture réservée au propriétaire ('team' : lecture aussi)


def allowed(role, zone, writing):
    if zone in EVERYONE:
        return True
    hidden, writable = RULES.get(role, ({zone}, set()))
    if zone in hidden or zone == 'team':
        return False
    if not writing:
        return True
    return zone not in OWNER_ONLY if writable is None else zone in writable


class TeamPermission(IsAuthenticated):
    message = "Votre rôle dans l'équipe ne permet pas cette action."

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if Farm.objects.filter(owner=request.user).exists():
            return True
        member = FarmMember.objects.filter(user=request.user).first()
        if member is None:
            return True  # pas encore d'exploitation : les vues répondent « aucune exploitation »
        zone = request.path.split('/enterprise/', 1)[-1].split('/', 1)[0]
        return allowed(member.role, zone, request.method not in SAFE_METHODS)
