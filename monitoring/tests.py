from datetime import date

from django.test import TestCase
from django.urls import reverse

from accounts.models import User

from .models import TallyRecord, parse_period
from .services import daily_totals_raw, fmt_co2


def mk_user(name, role):
    return User.objects.create_user(username=name, password="Tr0ub4dor&3-horse", role=role)


class ModelTests(TestCase):
    def test_co2_and_totals(self):
        r = TallyRecord.objects.create(date=date(2026, 5, 18), period="8:00 AM - 10:00 AM",
                                       c1=1, c2=2, c3=0, c4=0, c5=0, c6=1)
        self.assertEqual(r.period, "8:00 AM – 10:00 AM")      # normalised
        self.assertEqual(r.total_vehicles, 4)
        self.assertEqual(r.co2_grams, 0 + 2 * 50 + 144)

    def test_period_validation(self):
        with self.assertRaises(Exception):
            parse_period("'; DROP TABLE monitoring_tallyrecord; --")
        with self.assertRaises(Exception):
            parse_period("25:00 AM - 10:00 AM")

    def test_fmt_co2(self):
        self.assertEqual(fmt_co2(0), "0 g")
        self.assertEqual(fmt_co2(999), "999 g")
        self.assertEqual(fmt_co2(1500), "1.50 kg")
        self.assertEqual(fmt_co2(2_500_000), "2.50 t")


class AccessControlTests(TestCase):
    def setUp(self):
        self.viewer, self.encoder, self.admin = (mk_user("v", "viewer"), mk_user("e", "encoder"), mk_user("a", "admin"))
        self.rec = TallyRecord.objects.create(date=date(2026, 5, 18), period="8:00 AM – 10:00 AM", c2=5)
        self.payload = {"date": "2026-05-19", "period": "8:00 AM – 10:00 AM",
                        "c1": 0, "c2": 3, "c3": 0, "c4": 0, "c5": 0, "c6": 0}

    def test_viewer_is_read_only(self):
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(reverse("monitoring:dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("monitoring:report")).status_code, 200)
        self.assertEqual(self.client.get(reverse("monitoring:record_create")).status_code, 403)
        self.assertEqual(self.client.post(reverse("monitoring:record_create"), self.payload).status_code, 403)
        self.assertEqual(self.client.post(reverse("monitoring:record_edit", args=[self.rec.pk]), self.payload).status_code, 403)
        self.assertEqual(self.client.post(reverse("monitoring:record_delete", args=[self.rec.pk])).status_code, 403)
        self.assertEqual(TallyRecord.objects.count(), 1)

    def test_encoder_can_add_edit_but_not_delete(self):
        self.client.force_login(self.encoder)
        self.assertEqual(self.client.post(reverse("monitoring:record_create"), self.payload).status_code, 302)
        self.assertEqual(TallyRecord.objects.count(), 2)
        self.assertEqual(TallyRecord.objects.latest("id").created_by, self.encoder)
        self.client.post(reverse("monitoring:record_edit", args=[self.rec.pk]), {**self.payload, "c2": 9})
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.c2, 9)
        self.assertEqual(self.client.post(reverse("monitoring:record_delete", args=[self.rec.pk])).status_code, 403)
        self.assertEqual(TallyRecord.objects.count(), 2)

    def test_admin_can_delete_via_post_only(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("monitoring:record_delete", args=[self.rec.pk])).status_code, 405)
        self.client.post(reverse("monitoring:record_delete", args=[self.rec.pk]))
        self.assertEqual(TallyRecord.objects.count(), 0)

    def test_buttons_hidden_without_privilege(self):
        self.client.force_login(self.viewer)
        html = self.client.get(reverse("monitoring:log")).content.decode()
        self.assertNotIn(reverse("monitoring:record_create"), html)
        self.assertNotIn("/delete/", html)

    def test_negative_counts_rejected(self):
        self.client.force_login(self.encoder)
        r = self.client.post(reverse("monitoring:record_create"), {**self.payload, "c1": -4})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(TallyRecord.objects.count(), 1)


class SqlInjectionTests(TestCase):
    def setUp(self):
        self.admin = mk_user("a", "admin")
        TallyRecord.objects.create(date=date(2026, 5, 18), period="8:00 AM – 10:00 AM", c2=5)
        self.client.force_login(self.admin)

    def test_query_string_payloads_are_inert(self):
        evil = ["1 OR 1=1", "1; DROP TABLE monitoring_tallyrecord;--", "' OR '1'='1"]
        for e in evil:
            self.assertEqual(self.client.get(reverse("monitoring:dashboard"), {"type": e}).status_code, 200)
            self.assertEqual(self.client.get(reverse("monitoring:log"), {"date": e}).status_code, 200)
        self.assertEqual(TallyRecord.objects.count(), 1)

    def test_form_payload_in_period_rejected(self):
        r = self.client.post(reverse("monitoring:record_create"), {
            "date": "2026-05-19", "period": "x'); DROP TABLE monitoring_tallyrecord;--",
            "c1": 0, "c2": 0, "c3": 0, "c4": 0, "c5": 0, "c6": 0})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(TallyRecord.objects.count(), 1)

    def test_non_numeric_url_ids_do_not_match(self):
        self.assertEqual(self.client.get("/log/1%20OR%201=1/edit/").status_code, 404)

    def test_raw_sql_helper_binds_parameters(self):
        rows = daily_totals_raw("2026-05-01", "2026-05-31")
        self.assertEqual(len(rows), 1)
        rows = daily_totals_raw("2027-01-01' OR '1'='1", "2027-12-31'; DROP TABLE monitoring_tallyrecord;--")
        self.assertEqual(rows, [])                           # treated as plain text, not SQL
        self.assertEqual(TallyRecord.objects.count(), 1)
