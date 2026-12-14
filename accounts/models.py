from django.contrib.auth.models import AbstractUser, Group, UserManager
from django.db import models

from . import roles


class VMSUserManager(UserManager):
    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault("role", roles.ROLE_ADMIN)
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    """Custom user with a single role. Passwords are hashed by Django's
    PASSWORD_HASHERS (Argon2id first); the raw password is never stored."""

    role = models.CharField(
        max_length=20, choices=roles.ROLE_CHOICES, default=roles.ROLE_VIEWER,
        help_text="Determines which privileges this account receives.",
    )

    objects = VMSUserManager()

    class Meta:
        permissions = [
            ("manage_users", "Can create, edit and deactivate user accounts"),
            ("manage_roles", "Can edit the privileges granted to each role"),
        ]

    def __str__(self):
        return self.username

    @property
    def role_label(self):
        return roles.ROLE_LABELS.get(self.role, self.role)

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        self.sync_role_group()

    def sync_role_group(self):
        """Keep group membership in step with `role` (exactly one role group)."""
        target, _ = Group.objects.get_or_create(name=roles.GROUP_NAMES[self.role])
        others = Group.objects.filter(name__in=roles.GROUP_NAMES.values()).exclude(pk=target.pk)
        self.groups.remove(*others)
        self.groups.add(target)
