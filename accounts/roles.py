"""Role → privilege definitions.

A *role* is a Django Group whose name is the role label. A *privilege* is a
Django Permission. Users get exactly one role (User.role) and therefore the
permissions of that group. Administrators can change what Encoder/Viewer may do
from the "Roles & Privileges" page; the Admin role is locked to full access so
nobody can lock themselves out.
"""
from django.contrib.auth.models import Group, Permission
from django.db.models import Q

ROLE_ADMIN = "admin"
ROLE_ENCODER = "encoder"
ROLE_VIEWER = "viewer"

ROLE_CHOICES = [
    (ROLE_ADMIN, "Administrator"),
    (ROLE_ENCODER, "Data Encoder"),
    (ROLE_VIEWER, "Viewer"),
]
ROLE_LABELS = dict(ROLE_CHOICES)
GROUP_NAMES = {role: label for role, label in ROLE_CHOICES}   # role → Group.name
EDITABLE_ROLES = [ROLE_ENCODER, ROLE_VIEWER]

# (app_label, codename, human label) – every privilege the UI knows about.
PRIVILEGES = [
    ("monitoring", "view_tallyrecord", "View dashboard & entry log"),
    ("monitoring", "export_report", "Export PDF reports"),
    ("monitoring", "add_tallyrecord", "Record new vehicle tallies"),
    ("monitoring", "change_tallyrecord", "Edit tally records"),
    ("monitoring", "delete_tallyrecord", "Delete tally records"),
    ("accounts", "manage_users", "Manage user accounts & roles"),
    ("accounts", "manage_roles", "Edit role privileges"),
]

_VIEWER = ["monitoring.view_tallyrecord", "monitoring.export_report"]
_ENCODER = _VIEWER + ["monitoring.add_tallyrecord", "monitoring.change_tallyrecord"]
_ADMIN = _ENCODER + [
    "monitoring.delete_tallyrecord",
    "accounts.manage_users",
    "accounts.manage_roles",
]
DEFAULT_PRIVILEGES = {ROLE_VIEWER: _VIEWER, ROLE_ENCODER: _ENCODER, ROLE_ADMIN: _ADMIN}


def privilege_queryset():
    """Permission rows for every privilege listed in PRIVILEGES (and no others)."""
    q = Q()
    for app_label, codename, _ in PRIVILEGES:
        q |= Q(content_type__app_label=app_label, codename=codename)
    return Permission.objects.filter(q).select_related("content_type")


def _perms_for(dotted):
    q = Q()
    for item in dotted:
        app_label, codename = item.split(".")
        q |= Q(content_type__app_label=app_label, codename=codename)
    return Permission.objects.filter(q)


def ensure_roles(reset=False):
    """Create the role groups. Existing Encoder/Viewer customisations are kept
    unless reset=True. The Admin group is always restored to full access."""
    for role, label in ROLE_CHOICES:
        group, created = Group.objects.get_or_create(name=label)
        if created or reset or role == ROLE_ADMIN:
            group.permissions.set(_perms_for(DEFAULT_PRIVILEGES[role]))
