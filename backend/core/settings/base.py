"""
Django settings for core project.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Build paths inside the project like this: BASE_DIR / 'subdir'.
# Updated to parent.parent.parent because this file is in core/settings/base.py
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# Load environment variables from .env : celui de la racine du dépôt d'abord (clés partagées),
# puis backend/.env ; une variable déjà définie n'est jamais écrasée.
load_dotenv(BASE_DIR.parent / '.env')
load_dotenv(BASE_DIR / '.env')

# SECURITY WARNING: keep the secret key used in production secret!
# Valeur de repli réservée au développement/CI : prod.py refuse de démarrer sans SECRET_KEY.
SECRET_KEY = os.getenv('SECRET_KEY', 'django-insecure-dev-only-do-not-use-in-production')

GROQ_API_KEY = os.getenv('API_KEY_GROQ') or os.getenv('GROQ_API_KEY')
GROQ_MODEL = os.getenv('GROQ_MODEL', 'qwen/qwen3.8-27b')
GEMINI_API_KEY = os.getenv('API_KEY_GEMINI') or os.getenv('GEMINI_API_KEY')
GEMINI_MODEL = os.getenv('GEMINI_MODEL', 'gemini-3.8-flash')
GROQ_VISION_MODEL = os.getenv('GROQ_VISION_MODEL', GROQ_MODEL)
# Remise d'équerre des transcriptions vocales (apps/ai_assistant/voice.py)
GROQ_VOICE_REPAIR_MODEL = os.getenv('GROQ_VOICE_REPAIR_MODEL', 'openai/gpt-oss-20b')
# Assistant du site web des grandes exploitations : SES clés Groq (« cle1,cle2 », bascule automatique), distinctes de
# celles de l'application mobile, et ses modèles par ordre de préférence
ENTERPRISE_GROQ_API_KEYS = [k.strip() for k in os.getenv('ENTERPRISE_GROQ_API_KEYS', '').split(',') if k.strip()]
ENTERPRISE_GROQ_MODELS = [m.strip() for m in os.getenv(
    'ENTERPRISE_GROQ_MODELS', f'{GROQ_MODEL},openai/gpt-oss-120b,openai/gpt-oss-20b').split(',') if m.strip()]
# Plusieurs clés Gemini possibles (rotation automatique quand l'une atteint son quota) : GEMINI_API_KEYS="cle1,cle2"


def unique_keys(*raw_values):
    """Fusionne des listes de clés « a,b » (ou des clés seules) en une liste sans vide ni doublon, ordre conservé."""
    return list(dict.fromkeys(key.strip() for raw in raw_values for key in (raw or '').split(',') if key.strip()))


GEMINI_API_KEYS = unique_keys(os.getenv('GEMINI_API_KEYS'), GEMINI_API_KEY)

# Orchestration des modèles de langage (apps/ai_assistant/llm.py)
AI_PROVIDER_ORDER = os.getenv('AI_PROVIDER_ORDER', 'groq,gemini')                  # texte : premier = prioritaire
AI_VISION_PROVIDER_ORDER = os.getenv('AI_VISION_PROVIDER_ORDER', 'groq,gemini')    # analyse de photo
AI_GROQ_FALLBACK_MODELS = os.getenv('AI_GROQ_FALLBACK_MODELS', 'openai/gpt-oss-120b,openai/gpt-oss-20b')
AI_GEMINI_FALLBACK_MODELS = os.getenv('AI_GEMINI_FALLBACK_MODELS', 'gemini-3.5-flash,gemini-3.5-flash-lite')
# Budget TOTAL d'une demande, repli entre fournisseurs compris. Il doit rester sous le timeout de gunicorn et de nginx (60 s),
# sinon le serveur coupe la requête en plein repli et l'utilisateur reçoit une erreur 502 au lieu d'un message clair.
AI_TOTAL_BUDGET_SECONDS = float(os.getenv('AI_TOTAL_BUDGET_SECONDS', '25'))
AI_ATTEMPT_TIMEOUT_SECONDS = float(os.getenv('AI_ATTEMPT_TIMEOUT_SECONDS', '10'))
AI_VISION_ATTEMPT_TIMEOUT_SECONDS = float(os.getenv('AI_VISION_ATTEMPT_TIMEOUT_SECONDS', '20'))
AI_MAX_ATTEMPTS = int(os.getenv('AI_MAX_ATTEMPTS', '4'))
AI_DAILY_CALLS_PER_USER = int(os.getenv('AI_DAILY_CALLS_PER_USER', '150'))          # réponses de modèle par utilisateur et par jour
AI_STORAGE_ADVICE_ASYNC = os.getenv('AI_STORAGE_ADVICE_ASYNC', 'True').lower() in ('true', '1', 't')

# Sites dont les informations peuvent alimenter les fiches agronomiques (sources institutionnelles).
# Une proposition dont la source n'est pas sur l'un de ces domaines (en https) ne peut pas être approuvée.
TRUSTED_WEB_DOMAINS = [
    d.strip().lower() for d in os.getenv(
        'TRUSTED_WEB_DOMAINS',
        'agriculture.gouv.sn,dapsa.gouv.sn,isra.sn,ancar.sn,saed.sn,anacim.sn,fao.org,cirad.fr,ifdc.org,'
        'africarice.org,africarice-fr.org,isra-bame.sn,inter-reseaux.org,cgiar.org,icrisat.org,ird.fr,comite-costea.fr,wur.nl,cta.int'
    ).split(',') if d.strip()
]

# Inscription : exiger l'acceptation de la politique de confidentialité (privacy_accepted=true).
PRIVACY_CONSENT_REQUIRED = os.getenv('PRIVACY_CONSENT_REQUIRED', 'False').lower() in ('true', '1', 't')
FIREBASE_CREDENTIALS_PATH = os.getenv('FIREBASE_CREDENTIALS_PATH')

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = os.getenv('DEBUG', 'False').lower() in ('true', '1', 't')

# OTP : sans passerelle SMS, le code n'est renvoye dans la reponse API (mode demonstration) que si
# OTP_DEMO_MODE est actif. Ne JAMAIS l'activer en production : le code permettrait de reinitialiser
# n'importe quel mot de passe.
OTP_DEMO_MODE = os.getenv('OTP_DEMO_MODE', str(DEBUG)).lower() in ('true', '1', 't')
OTP_MAX_ATTEMPTS = int(os.getenv('OTP_MAX_ATTEMPTS', '5'))
# Inscription : exiger un code OTP valide (sinon l'OTP n'est qu'un controle cote application).
# DESACTIVE jusqu'a decision contraire : l'inscription ne doit jamais bloquer sur le code.
OTP_REQUIRED_FOR_REGISTER = os.getenv('OTP_REQUIRED_FOR_REGISTER', 'False').lower() in ('true', '1', 't')
# Code unique utilise a l'inscription tant qu'aucune passerelle SMS n'est branchee (vide = code aleatoire).
# VIDE PAR DEFAUT : seule la configuration locale le renseigne (voir local.py), et la production refuse de demarrer
# s'il est defini (voir prod.py). Ne s'applique JAMAIS a la reinitialisation de mot de passe : un code connu de tous
# permettrait de prendre le controle de n'importe quel compte.
OTP_REGISTER_FIXED_CODE = os.getenv('OTP_REGISTER_FIXED_CODE', '').strip()

ALLOWED_HOSTS = [h.strip() for h in os.getenv('ALLOWED_HOSTS', 'localhost,127.0.0.1,10.0.2.2').split(',') if h.strip()]

# Application definition
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third party
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    # Local apps
    "apps.users",
    "apps.agriculture",
    "apps.markets",
    "apps.weather",
    "apps.notifications",
    "apps.ai_assistant",
    "apps.analytics",
    "apps.inventory",
    "apps.finances",
    "apps.privacy",
    "apps.enterprise",
    "apps.administration",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "corsheaders.middleware.CorsMiddleware", # CORS
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "core.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "core.wsgi.application"

# Database Configuration (PostgreSQL avec fallback SQLite pour le développement local)
USE_POSTGRES = os.getenv('USE_POSTGRES', 'False').lower() in ('true', '1', 't')
DB_NAME = os.getenv('DB_NAME', 'naatal_agro_db')
DB_USER = os.getenv('DB_USER', 'postgres')
DB_PASSWORD = os.getenv('DB_PASSWORD', '')
DB_HOST = os.getenv('DB_HOST', '127.0.0.1')
DB_PORT = os.getenv('DB_PORT', '5432')

if USE_POSTGRES and DB_PASSWORD and DB_PASSWORD != 'VOTRE_MOT_DE_PASSE_ICI':
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': DB_NAME,
            'USER': DB_USER,
            'PASSWORD': DB_PASSWORD,
            'HOST': DB_HOST,
            'PORT': DB_PORT,
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }


def cache_settings(backend):
    """
    Cache de l'application. En mémoire par défaut (développement : un seul processus).

    En production, gunicorn lance plusieurs workers : avec un cache en mémoire, chacun compte ses propres tentatives et
    ses propres pannes (3 workers = 3 fois les limites de débit, et un fournisseur d'IA en panne n'est écarté que par le
    worker qui l'a constaté). ``CACHE_BACKEND=db`` utilise une table de la base commune, créée par
    ``manage.py createcachetable`` : limites et disjoncteurs sont alors partagés. Redis conviendrait aussi, mais ajoute un service.
    """
    if str(backend).lower() == 'db':
        return {'default': {'BACKEND': 'django.core.cache.backends.db.DatabaseCache', 'LOCATION': 'naatal_cache'}}
    return {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}


CACHES = cache_settings(os.getenv('CACHE_BACKEND', 'locmem'))

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Custom User Model
AUTH_USER_MODEL = 'users.User'

LANGUAGE_CODE = "fr-fr"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# CORS : fermé par défaut, ouvert uniquement via local.py ou CORS_ALLOWED_ORIGINS
CORS_ALLOW_ALL_ORIGINS = False
CORS_ALLOWED_ORIGINS = [o.strip() for o in os.getenv('CORS_ALLOWED_ORIGINS', '').split(',') if o.strip()]

# REST Framework configuration
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_PAGINATION_CLASS': 'core.pagination.OptionalPageNumberPagination',
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': {
        'anon': '100/minute',
        'user': '1000/minute',
        # Limites dédiées (vues avec throttle_scope)
        'auth': '10/minute',
        'ai': '60/hour',
        'ai_web': '150/hour',  # assistant du site web (ses propres clés)
        # Itinéraires : chaque appel interroge un service externe (public, donc limité par adresse)
        'route': '30/minute',
        # Transcription en direct : un morceau toutes les ~2 secondes pendant que la personne parle
        'voice_live': '1500/hour',
    }
}

from datetime import timedelta
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(days=1),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'UPDATE_LAST_LOGIN': True,
}

# Configuration de journalisation centralisée (Logging)
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '[{asctime}] {levelname} [{name}:{lineno}] {message}',
            'style': '{',
        },
        'simple': {
            'format': '{levelname} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': os.getenv('DJANGO_LOG_LEVEL', 'INFO'),
    },
    'loggers': {
        'django': {
            'handlers': ['console'],
            'level': os.getenv('DJANGO_LOG_LEVEL', 'INFO'),
            'propagate': False,
        },
        'apps': {
            'handlers': ['console'],
            'level': 'DEBUG' if DEBUG else 'INFO',
            'propagate': False,
        },
    },
}

# Naatal IA — seuils des analyses métier (hypothèses de travail, à valider avec des agriculteurs ; voir analysis.py)
ANALYSIS_ANOMALY_RATIO = float(os.getenv('ANALYSIS_ANOMALY_RATIO', '1.5'))              # hausse anormale : >= 1,5 × la référence…
ANALYSIS_ANOMALY_MIN_INCREASE = float(os.getenv('ANALYSIS_ANOMALY_MIN_INCREASE', '10000'))  # …ET au moins +10 000 FCFA
ANALYSIS_STOCK_CRITICAL_DAYS = int(os.getenv('ANALYSIS_STOCK_CRITICAL_DAYS', '7'))       # rupture imminente sous 7 jours de ventes
ANALYSIS_STOCK_WARNING_DAYS = int(os.getenv('ANALYSIS_STOCK_WARNING_DAYS', '14'))        # à surveiller sous 14 jours
ANALYSIS_SEASON_DAYS = int(os.getenv('ANALYSIS_SEASON_DAYS', '120'))                     # « saison » = N derniers jours

# Optimisation drastique de la vitesse d'exécution des tests (MD5 au lieu de PBKDF2 720k iterations)
import sys
if 'test' in sys.argv:
    PASSWORD_HASHERS = [
        'django.contrib.auth.hashers.MD5PasswordHasher',
    ]
    REST_FRAMEWORK['DEFAULT_THROTTLE_CLASSES'] = []
    REST_FRAMEWORK['DEFAULT_THROTTLE_RATES'].update({'auth': '10000/minute', 'ai': '10000/minute', 'route': '10000/minute', 'voice_live': '10000/minute', 'ai_web': '10000/minute'})

    # Les tests ne doivent JAMAIS appeler un vrai service d'IA (les clés du .env sont chargées) : sans clé, les
    # fournisseurs sont « non configurés ». Un test d'orchestration injecte ses propres faux fournisseurs ou ses clés.
    GROQ_API_KEY = None
    GEMINI_API_KEY = None
    GEMINI_API_KEYS = []
    ENTERPRISE_GROQ_API_KEYS = []
    AI_STORAGE_ADVICE_ASYNC = False
    AI_LIVE_WEATHER = False  # les tests n'appellent jamais la source météo ; un test dédié la simule
