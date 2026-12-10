from rest_framework import views, permissions, status, generics
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.response import Response
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from apps.privacy.policy import POLICY_VERSION

from .phone import clean_phone, normalize_phone
from .models import OTPToken

User = get_user_model()

def login_username(identifier):
    """
    Identifiant saisi à la connexion (numéro de téléphone OU adresse e-mail) -> ``username`` du compte.
    Une adresse portée par plusieurs anciens comptes est ambiguë : la connexion échoue plutôt que d'en choisir un.
    """
    identifier = str(identifier or '').strip()
    if '@' not in identifier:
        return clean_phone(identifier)
    matches = list(User.objects.filter(email__iexact=identifier)[:2])
    return matches[0].username if len(matches) == 1 else identifier.lower()


EMAIL_TAKEN = "Cette adresse e-mail est déjà associée à un compte."


def email_taken(email, exclude_pk=None):
    """Vrai si un autre compte utilise déjà cette adresse (comme e-mail ou comme identifiant)."""
    users = User.objects.filter(Q(email__iexact=email) | Q(username__iexact=email))
    if exclude_pk is not None:
        users = users.exclude(pk=exclude_pk)
    return users.exists()


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Le mobile envoie « phone_number » ; le web envoie « phone_number » ou « email »
        self.fields['phone_number'] = serializers.CharField(required=False, allow_blank=True)
        self.fields['email'] = serializers.CharField(required=False, allow_blank=True)
        del self.fields[self.username_field]

    def validate(self, attrs):
        phone = attrs.pop('phone_number', '')
        email = attrs.pop('email', '')
        identifier = (email or phone).strip()
        if not identifier:
            raise serializers.ValidationError(
                {'phone_number': ["Saisissez votre numéro de téléphone ou votre adresse e-mail."]})
        attrs[self.username_field] = login_username(identifier)
        data = super().validate(attrs)
        
        # Add user details to response
        data['role'] = self.user.role
        data['location'] = self.user.location
        data['full_name'] = self.user.first_name
        
        return data

class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'auth'

class RegisterSerializer(serializers.ModelSerializer):
    # Téléphone OU adresse e-mail : au moins l'un des deux (voir validate)
    phone_number = serializers.CharField(write_only=True, required=False, allow_blank=True, default='')
    full_name = serializers.CharField(write_only=True)
    password = serializers.CharField(write_only=True)
    language = serializers.CharField(write_only=True, required=False, default='fr')
    location = serializers.CharField(write_only=True, required=False, allow_blank=True, default='')
    # Un compte administrateur ne se crée jamais par l'inscription publique
    role = serializers.ChoiceField(choices=[('farmer', 'Agriculteur')], write_only=True, required=False, default='farmer')
    email = serializers.EmailField(write_only=True, required=False, allow_blank=True, default='')
    date_of_birth = serializers.DateField(write_only=True, required=False, allow_null=True)
    main_crops = serializers.JSONField(write_only=True, required=False, default=list)
    privacy_accepted = serializers.BooleanField(write_only=True, required=False, default=False)
    otp_code = serializers.CharField(write_only=True, required=False, allow_blank=True, default='')

    class Meta:
        model = User
        fields = ('phone_number', 'full_name', 'password', 'language', 'location', 'role', 'email', 'date_of_birth', 'main_crops', 'privacy_accepted', 'otp_code')

    def validate_phone_number(self, value):
        if not value.strip():
            return ''
        try:
            cleaned = normalize_phone(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc))
        if User.objects.filter(username=cleaned).exists() or User.objects.filter(phone=cleaned).exists():
            raise serializers.ValidationError("Ce numéro de téléphone est déjà associé à un compte.")
        return cleaned

    def validate_email(self, value):
        value = value.strip().lower()
        if value and email_taken(value):
            raise serializers.ValidationError(EMAIL_TAKEN)
        return value

    def validate(self, attrs):
        identifier = attrs['phone_number'] or attrs.get('email', '')
        if not identifier:
            raise serializers.ValidationError(
                {'phone_number': ["Indiquez un numéro de téléphone ou une adresse e-mail."]})
        # Le validateur de similarité compare le mot de passe aux données du compte futur
        candidate = User(
            username=identifier,
            phone=attrs['phone_number'],
            first_name=attrs.get('full_name', ''),
            email=attrs.get('email', ''),
        )
        try:
            validate_password(attrs['password'], user=candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({'password': list(exc.messages)})
        if settings.PRIVACY_CONSENT_REQUIRED and not attrs.get('privacy_accepted'):
            raise serializers.ValidationError({'privacy_accepted': ["L'acceptation de la politique de confidentialité est obligatoire."]})
        attrs['otp_token'] = None
        if settings.OTP_REQUIRED_FOR_REGISTER:
            if not attrs['phone_number']:
                raise serializers.ValidationError({'phone_number': ["Un numéro de téléphone est obligatoire."]})
            token = OTPToken.verify_code(attrs['phone_number'], 'register', attrs.get('otp_code', ''))
            if token is None:
                raise serializers.ValidationError({'otp_code': ['Code de vérification invalide ou expiré.']})
            attrs['otp_token'] = token
        elif attrs.get('otp_code'):
            # Code non exigé : s'il est juste on le consomme, sinon on l'ignore (jamais de blocage à l'inscription)
            attrs['otp_token'] = OTPToken.verify_code(attrs['phone_number'], 'register', attrs['otp_code'])
        return attrs

    def validate_main_crops(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError("Le champ 'main_crops' doit être une liste de cultures.")
        return [str(c).strip() for c in value if str(c).strip()]

    def create(self, validated_data):
        phone_num = validated_data['phone_number']
        otp_token = validated_data.get('otp_token')
        user = User.objects.create_user(
            username=phone_num or validated_data['email'],
            phone=phone_num or None,
            password=validated_data['password'],
            first_name=validated_data['full_name'],
            language=validated_data.get('language', 'fr'),
            location=validated_data.get('location', ''),
            role=validated_data.get('role', 'farmer'),
            email=validated_data.get('email', ''),
            date_of_birth=validated_data.get('date_of_birth'),
            main_crops=validated_data.get('main_crops', [])
        )
        if validated_data.get('privacy_accepted'):
            user.privacy_accepted_at = timezone.now()
            user.privacy_policy_version = POLICY_VERSION
            user.save(update_fields=['privacy_accepted_at', 'privacy_policy_version'])
        if otp_token is not None:
            otp_token.is_used = True
            otp_token.save(update_fields=['is_used'])
        return user

class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'auth'
    serializer_class = RegisterSerializer

class UpdateFCMTokenView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, *args, **kwargs):
        token = request.data.get('fcm_token')
        if not token:
            return Response({"error": "Le paramètre 'fcm_token' est requis."}, status=status.HTTP_400_BAD_REQUEST)
        
        user = request.user
        user.fcm_token = token
        user.save()
        return Response({"status": "Token mis à jour avec succès."})

class UserProfileSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(required=False, allow_blank=True)
    crops_count = serializers.SerializerMethodField()
    # Champ ajouté (lecture seule) : l'accès réel reste vérifié par chaque route d'administration
    is_platform_admin = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            'id',
            'phone',
            'username',
            'email',
            'first_name',
            'last_name',
            'full_name',
            'role',
            'location',
            'language',
            'date_of_birth',
            'main_crops',
            'date_joined',
            'crops_count',
            'is_platform_admin',
        )
        # Le téléphone est l'identifiant de connexion : il ne se modifie pas par le profil
        read_only_fields = ('id', 'username', 'phone', 'role', 'date_joined', 'crops_count', 'is_platform_admin')

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        name = f"{instance.first_name} {instance.last_name}".strip()
        ret['full_name'] = name if name else instance.first_name or instance.username
        return ret

    def get_is_platform_admin(self, obj):
        from apps.administration.permissions import is_platform_admin
        return is_platform_admin(obj)

    def get_crops_count(self, obj):
        if hasattr(obj, 'crops'):
            return obj.crops.count()
        return len(obj.main_crops or [])

    def validate_main_crops(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError("Le champ 'main_crops' doit être une liste de cultures.")
        return [str(c).strip() for c in value if str(c).strip()]

    def validate_email(self, value):
        value = (value or '').strip().lower()
        user = self.instance
        if user is None:
            return value
        if value and value != (user.email or '').lower() and email_taken(value, user.pk):
            raise serializers.ValidationError(EMAIL_TAKEN)
        if not value and not user.phone:
            raise serializers.ValidationError("L'adresse e-mail est votre identifiant de connexion : elle est obligatoire.")
        return value

    def update(self, instance, validated_data):
        # Compte créé par e-mail : l'identifiant suit la nouvelle adresse
        new_email = validated_data.get('email')
        if new_email and not instance.phone and '@' in instance.username:
            instance.username = new_email
        if 'full_name' in validated_data:
            full_name = validated_data.pop('full_name').strip()
            if full_name:
                parts = full_name.split(' ', 1)
                instance.first_name = parts[0]
                instance.last_name = parts[1] if len(parts) > 1 else ''
            else:
                instance.first_name = ''
                instance.last_name = ''
        if 'language' in validated_data and validated_data['language']:
            validated_data['language'] = validated_data['language'].lower()
        return super().update(instance, validated_data)

class MeView(views.APIView):
    """
    Endpoint retournant ou mettant à jour les données complètes de l'utilisateur connecté.
    Supporte GET et PATCH.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        serializer = UserProfileSerializer(request.user)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request, *args, **kwargs):
        user = request.user
        serializer = UserProfileSerializer(user, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class UpdateProfileView(views.APIView):
    """
    Endpoint compatible rétroactivement avec l'ancien contrat /profile/update/.
    Utilise le même UserProfileSerializer validé.
    """
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, *args, **kwargs):
        user = request.user
        serializer = UserProfileSerializer(user, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({
                "status": "Profil mis à jour avec succès.",
                "user": serializer.data
            }, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class LogoutView(views.APIView):
    """
    Déconnexion : invalide (liste noire) le jeton de rafraîchissement envoyé par le mobile.
    Après cet appel, ce jeton ne peut plus servir à obtenir un nouvel accès.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, *args, **kwargs):
        refresh = request.data.get('refresh')
        if not refresh or not isinstance(refresh, str):
            return Response({"error": "Le paramètre 'refresh' est requis."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            token = RefreshToken(refresh)
        except TokenError:
            return Response({"error": "Jeton de rafraîchissement invalide ou expiré."}, status=status.HTTP_400_BAD_REQUEST)
        if str(token.get('user_id')) != str(request.user.pk):
            return Response({"error": "Ce jeton n'appartient pas à l'utilisateur connecté."}, status=status.HTTP_403_FORBIDDEN)
        token.blacklist()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)

    def validate_old_password(self, value):
        if not self.context['request'].user.check_password(value):
            raise serializers.ValidationError("Mot de passe actuel incorrect.")
        return value

    def validate(self, attrs):
        user = self.context['request'].user
        if attrs['old_password'] == attrs['new_password']:
            raise serializers.ValidationError({'new_password': ["Le nouveau mot de passe doit être différent de l'actuel."]})
        try:
            validate_password(attrs['new_password'], user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({'new_password': list(exc.messages)})
        return attrs


class ChangePasswordView(views.APIView):
    """
    Changement de mot de passe. Toutes les sessions ouvertes (jetons de rafraîchissement
    en circulation) sont invalidées : l'appelant doit se reconnecter avec le nouveau mot de passe.
    """
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'auth'

    def post(self, request, *args, **kwargs):
        serializer = ChangePasswordSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        user = request.user
        user.set_password(serializer.validated_data['new_password'])
        user.save(update_fields=['password'])
        for outstanding in OutstandingToken.objects.filter(user=user):
            BlacklistedToken.objects.get_or_create(token=outstanding)
        return Response(status=status.HTTP_204_NO_CONTENT)


class SendOTPSerializer(serializers.Serializer):
    phone_number = serializers.CharField()
    purpose = serializers.ChoiceField(choices=['register', 'password_reset'], default='register')

    def validate_phone_number(self, value):
        try:
            return normalize_phone(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc))


class SendOTPView(views.APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'auth'

    def post(self, request, *args, **kwargs):
        serializer = SendOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        phone = serializer.validated_data['phone_number']
        purpose = serializer.validated_data['purpose']

        if purpose == 'password_reset':
            if not User.objects.filter(username=phone).exists() and not User.objects.filter(phone=phone).exists():
                return Response(
                    {"error": "Aucun compte n'est associé à ce numéro de téléphone."},
                    status=status.HTTP_404_NOT_FOUND
                )

        token = OTPToken.generate_code(phone=phone, purpose=purpose)
        
        if settings.OTP_DEMO_MODE:
            import logging
            logging.getLogger(__name__).info("[OTP DEMO] Code pour %s (%s) : %s", phone, purpose, token.code)

        res_data = {
            "message": "Code de vérification envoyé avec succès par SMS.",
            "phone_number": phone,
            "expires_in_minutes": 15
        }
        # Le code n'est renvoyé que s'il n'y a pas de vrai SMS : mode démonstration, ou code d'inscription par défaut
        shows_code = settings.OTP_DEMO_MODE or (purpose == 'register' and bool(settings.OTP_REGISTER_FIXED_CODE))
        if shows_code:
            res_data["code"] = token.code
            res_data["demo"] = True

        return Response(res_data, status=status.HTTP_200_OK)


class VerifyOTPSerializer(serializers.Serializer):
    phone_number = serializers.CharField()
    code = serializers.CharField(max_length=6)
    purpose = serializers.ChoiceField(choices=['register', 'password_reset'], default='register')

    def validate_phone_number(self, value):
        try:
            return normalize_phone(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc))


class VerifyOTPView(views.APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'auth'

    def post(self, request, *args, **kwargs):
        serializer = VerifyOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        phone = serializer.validated_data['phone_number']
        code = serializer.validated_data['code'].strip()
        purpose = serializer.validated_data['purpose']

        token = OTPToken.verify_code(phone, purpose, code)

        if not token:
            return Response(
                {"error": "Code OTP invalide ou expiré."},
                status=status.HTTP_400_BAD_REQUEST
            )

        return Response({"valid": True, "message": "Code OTP vérifié avec succès."}, status=status.HTTP_200_OK)


class ResetPasswordSerializer(serializers.Serializer):
    phone_number = serializers.CharField()
    otp_code = serializers.CharField(max_length=6)
    new_password = serializers.CharField(write_only=True)

    def validate_phone_number(self, value):
        try:
            return normalize_phone(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc))

    def validate(self, attrs):
        phone = attrs['phone_number']
        user = User.objects.filter(username=phone).first() or User.objects.filter(phone=phone).first()
        if not user:
            raise serializers.ValidationError({"phone_number": "Aucun compte associé à ce numéro."})
        
        token = OTPToken.verify_code(phone, 'password_reset', attrs['otp_code'])
        if not token:
            raise serializers.ValidationError({"otp_code": "Code de vérification invalide ou expiré."})

        try:
            validate_password(attrs['new_password'], user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({'new_password': list(exc.messages)})

        attrs['user'] = user
        attrs['token'] = token
        return attrs


class ResetPasswordView(views.APIView):
    """
    Réinitialisation de mot de passe par SMS/OTP.
    Valide le code OTP envoyé par SMS, applique le nouveau mot de passe et révoque les sessions existantes.
    """
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'auth'

    def post(self, request, *args, **kwargs):
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data['user']
        token = serializer.validated_data['token']

        user.set_password(serializer.validated_data['new_password'])
        user.save(update_fields=['password'])

        token.is_used = True
        token.save(update_fields=['is_used'])

        for outstanding in OutstandingToken.objects.filter(user=user):
            BlacklistedToken.objects.get_or_create(token=outstanding)

        return Response({"message": "Mot de passe réinitialisé avec succès."}, status=status.HTTP_200_OK)

