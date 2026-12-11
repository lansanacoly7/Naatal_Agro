"""Équipe, et accès des membres aux écritures et aux cultures de l'exploitation."""
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers

from apps.agriculture.views import CropViewSet
from apps.finances.views import SaleViewSet, TransactionViewSet

from .access import TeamPermission
from .models import Farm, FarmMember
from .serializers import _FarmScopedSerializer
from .views import _FarmScopedViewSet, get_farm


class MemberSerializer(_FarmScopedSerializer):
    identifier = serializers.CharField(write_only=True, required=False, label="Téléphone ou e-mail")
    password = serializers.CharField(write_only=True, required=False)
    login = serializers.CharField(source='user.username', read_only=True)
    role_label = serializers.CharField(source='get_role_display', read_only=True)

    class Meta:
        model = FarmMember
        fields = ['id', 'full_name', 'role', 'role_label', 'login', 'identifier', 'password']

    def validate(self, attrs):
        if self.instance:
            attrs.pop('identifier', None)
            attrs.pop('password', None)
            return attrs
        User = get_user_model()
        identifier = (attrs.pop('identifier', '') or '').strip()
        password = attrs.get('password') or ''
        if '@' in identifier:
            identifier = identifier.lower()
            taken = User.objects.filter(email__iexact=identifier).exists()
        else:
            digits = identifier.replace(' ', '')
            if len(digits) == 9 and digits.isdigit():
                digits = '+221' + digits
            identifier = digits
            if not identifier.lstrip('+').isdigit():
                raise serializers.ValidationError({'identifier': "Indiquez un numéro de téléphone ou un e-mail."})
            taken = User.objects.filter(phone=identifier).exists()
        if taken or User.objects.filter(username__iexact=identifier).exists():
            raise serializers.ValidationError({'identifier': "Un compte existe déjà avec cet identifiant."})
        try:
            validate_password(password)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({'password': ' '.join(exc.messages)})
        attrs['identifier'] = identifier
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        identifier = validated_data.pop('identifier')
        password = validated_data.pop('password')
        email = identifier if '@' in identifier else ''
        user = get_user_model().objects.create_user(
            username=identifier, password=password, email=email, phone=None if email else identifier)
        return FarmMember.objects.create(user=user, **validated_data)


class MemberViewSet(_FarmScopedViewSet):
    model = FarmMember
    serializer_class = MemberSerializer
    permission_classes = [TeamPermission]

    def get_queryset(self):
        return super().get_queryset().select_related('user')

    def perform_destroy(self, instance):
        # Le compte a été créé pour l'équipe : le retirer supprime son accès
        instance.user.delete()


class _AsOwner:
    """Les données appartiennent au propriétaire : un membre autorisé les lit et les écrit en son nom."""
    permission_classes = [TeamPermission]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        request.user = get_farm(request.user).owner


class FarmTransactionViewSet(_AsOwner, TransactionViewSet):
    pass


class FarmSaleViewSet(_AsOwner, SaleViewSet):
    pass


class FarmCropViewSet(_AsOwner, CropViewSet):
    pass
