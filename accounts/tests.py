from django.contrib.auth.hashers import check_password, make_password
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from .models import User


def make(username, role, password="Tr0ub4dor&3-horse"):
    return User.objects.create_user(username=username, password=password, role=role)


class PasswordHashingTests(TestCase):
    def test_password_is_argon2_and_never_plaintext(self):
        u = make("hash1", "viewer", "S3cret-passphrase!")
        self.assertTrue(u.password.startswith("argon2$"))
        self.assertNotIn("S3cret-passphrase!", u.password)
        self.assertTrue(u.check_password("S3cret-passphrase!"))
        self.assertFalse(u.check_password("wrong"))

    def test_same_password_gets_different_salted_hashes(self):
        a, b = make("a1", "viewer", "Same-passphrase-1"), make("b1", "viewer", "Same-passphrase-1")
        self.assertNotEqual(a.password, b.password)

    def test_legacy_hash_is_upgraded_on_login(self):
        u = make("legacy", "viewer", "Legacy-passphrase-1")
        User.objects.filter(pk=u.pk).update(password=make_password("Legacy-passphrase-1", hasher="pbkdf2_sha256"))
        self.assertTrue(User.objects.get(pk=u.pk).password.startswith("pbkdf2_sha256$"))
        self.assertTrue(self.client.login(username="legacy", password="Legacy-passphrase-1"))
        self.assertTrue(User.objects.get(pk=u.pk).password.startswith("argon2$"))

    def test_weak_password_rejected_when_creating_user(self):
        admin = make("boss", "admin")
        self.client.force_login(admin)
        r = self.client.post(reverse("accounts:user_create"), {
            "username": "newbie", "role": "viewer", "is_active": "on",
            "password1": "12345678", "password2": "12345678"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.filter(username="newbie").exists())


class AuthenticationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = make("alice", "viewer")

    def test_anonymous_redirected_to_login(self):
        for name in ("monitoring:dashboard", "monitoring:log", "monitoring:report", "accounts:user_list"):
            r = self.client.get(reverse(name))
            self.assertEqual(r.status_code, 302)
            self.assertIn(reverse("accounts:login"), r["Location"])

    def test_login_success_and_logout_requires_post(self):
        r = self.client.post(reverse("accounts:login"), {"username": "alice", "password": "Tr0ub4dor&3-horse"})
        self.assertRedirects(r, reverse("monitoring:dashboard"), fetch_redirect_response=False)
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
        self.client.post(reverse("accounts:logout"))
        self.assertEqual(self.client.get(reverse("monitoring:dashboard")).status_code, 302)

    def test_generic_error_for_bad_user_or_bad_password(self):
        r1 = self.client.post(reverse("accounts:login"), {"username": "alice", "password": "nope"})
        r2 = self.client.post(reverse("accounts:login"), {"username": "ghost", "password": "nope"})
        self.assertContains(r1, "Invalid username or password.")
        self.assertContains(r2, "Invalid username or password.")

    def test_lockout_after_repeated_failures(self):
        for _ in range(5):
            self.client.post(reverse("accounts:login"), {"username": "alice", "password": "bad"})
        r = self.client.post(reverse("accounts:login"), {"username": "alice", "password": "Tr0ub4dor&3-horse"})
        self.assertContains(r, "Too many failed attempts")

    def test_inactive_user_cannot_log_in(self):
        User.objects.filter(pk=self.user.pk).update(is_active=False)
        self.assertFalse(self.client.login(username="alice", password="Tr0ub4dor&3-horse"))

    def test_open_redirect_blocked(self):
        r = self.client.post(reverse("accounts:login") + "?next=https://evil.example/",
                             {"username": "alice", "password": "Tr0ub4dor&3-horse"})
        self.assertEqual(r.status_code, 302)
        self.assertFalse(r["Location"].startswith("https://evil"))

    def test_sql_injection_in_login_is_just_a_bad_password(self):
        r = self.client.post(reverse("accounts:login"),
                             {"username": "alice' OR '1'='1' --", "password": "' OR '1'='1"})
        self.assertContains(r, "Invalid username or password.")
        self.assertEqual(User.objects.count(), 1)


class RolePrivilegeTests(TestCase):
    def setUp(self):
        self.viewer = make("v", "viewer")
        self.encoder = make("e", "encoder")
        self.admin = make("a", "admin")

    def test_role_assigns_group_and_permissions(self):
        self.assertTrue(self.viewer.has_perm("monitoring.view_tallyrecord"))
        self.assertFalse(self.viewer.has_perm("monitoring.add_tallyrecord"))
        self.assertTrue(self.encoder.has_perm("monitoring.add_tallyrecord"))
        self.assertFalse(self.encoder.has_perm("monitoring.delete_tallyrecord"))
        self.assertFalse(self.encoder.has_perm("accounts.manage_users"))
        self.assertTrue(self.admin.has_perm("accounts.manage_users"))
        self.assertTrue(self.admin.has_perm("monitoring.delete_tallyrecord"))

    def test_changing_role_swaps_group(self):
        self.viewer.role = "encoder"
        self.viewer.save()
        self.assertEqual(self.viewer.groups.count(), 1)
        self.assertEqual(self.viewer.groups.first().name, "Data Encoder")

    def test_user_admin_pages_forbidden_for_non_admins(self):
        for u in (self.viewer, self.encoder):
            self.client.force_login(u)
            self.assertEqual(self.client.get(reverse("accounts:user_list")).status_code, 403)
            self.assertEqual(self.client.get(reverse("accounts:roles")).status_code, 403)
            self.assertEqual(self.client.post(reverse("accounts:user_toggle", args=[self.admin.pk])).status_code, 403)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)

    def test_admin_can_change_role_but_not_own(self):
        self.client.force_login(self.admin)
        r = self.client.post(reverse("accounts:user_edit", args=[self.viewer.pk]),
                             {"email": "", "role": "encoder", "is_active": "on"})
        self.assertEqual(r.status_code, 302)
        self.viewer.refresh_from_db()
        self.assertEqual(self.viewer.role, "encoder")
        # attempt to demote self is ignored (field disabled)
        self.client.post(reverse("accounts:user_edit", args=[self.admin.pk]),
                         {"email": "", "role": "viewer", "is_active": "on"})
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.role, "admin")

    def test_admin_cannot_deactivate_self(self):
        self.client.force_login(self.admin)
        self.client.post(reverse("accounts:user_toggle", args=[self.admin.pk]))
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)

    def test_admin_edits_role_privileges(self):
        self.client.force_login(self.admin)
        from django.contrib.auth.models import Permission
        p = Permission.objects.get(content_type__app_label="monitoring", codename="export_report")
        v = Permission.objects.get(content_type__app_label="monitoring", codename="view_tallyrecord")
        r = self.client.post(reverse("accounts:roles"), {"role": "viewer", "viewer-permissions": [v.pk]})
        self.assertEqual(r.status_code, 302)
        viewer = User.objects.get(pk=self.viewer.pk)       # fresh instance → no cached perms
        self.assertFalse(viewer.has_perm("monitoring.export_report"))
        self.assertTrue(viewer.has_perm("monitoring.view_tallyrecord"))
        self.assertIsNotNone(p)

    def test_unknown_role_or_admin_role_cannot_be_edited(self):
        self.client.force_login(self.admin)
        r = self.client.post(reverse("accounts:roles"), {"role": "admin", "admin-permissions": []})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(User.objects.get(pk=self.admin.pk).has_perm("accounts.manage_roles"))
