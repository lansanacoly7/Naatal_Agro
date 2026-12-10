"""Accès à l'espace Administration : vérifié côté serveur sur chaque route, jamais par le seul navigateur."""
from rest_framework.permissions import BasePermission


def is_platform_admin(user):
    """Vrai pour un compte actif de l'équipe (``is_staff`` / superutilisateur) ou de rôle « admin »."""
    return bool(
        user and user.is_authenticated and user.is_active
        and (user.is_staff or user.is_superuser or getattr(user, 'role', '') == 'admin')
    )


class IsPlatformAdmin(BasePermission):
    message = "Accès réservé à l'administration de Naatal Agro."

    def has_permission(self, request, view):
        return is_platform_admin(request.user)
