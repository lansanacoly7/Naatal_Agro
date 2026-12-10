from django.apps import AppConfig


class EnterpriseConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.enterprise'
    verbose_name = 'Grandes exploitations'

    def ready(self):
        from . import signals  # noqa: F401
