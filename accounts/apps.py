from django.apps import AppConfig
from django.db.models.signals import post_migrate


def _bootstrap_roles(sender, **kwargs):
    # Runs once after every `migrate`; only acts for this app's own signal.
    if sender.name != "accounts":
        return
    from django.apps import apps as global_apps
    from django.contrib.auth.management import create_permissions

    # Make sure Permission rows exist before we attach them to role groups.
    for label in ("accounts", "monitoring"):
        create_permissions(global_apps.get_app_config(label), verbosity=0)

    from .roles import ensure_roles
    ensure_roles()


class AccountsConfig(AppConfig):
    name = "accounts"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self):
        post_migrate.connect(_bootstrap_roles, sender=self)
