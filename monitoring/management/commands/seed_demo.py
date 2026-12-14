"""Load the sample observations from the original prototype and create one
demo account per role with RANDOM passwords (printed once)."""
from datetime import date

from django.core.management.base import BaseCommand
from django.utils.crypto import get_random_string

from accounts.models import User
from accounts.roles import ROLE_ADMIN, ROLE_ENCODER, ROLE_VIEWER
from monitoring.models import TallyRecord

#            date          period                   2W-NM 2W-M 3W 4W-L 4W-M 4W+L   (order: nm2, m2, w3, l4, m4, large)
def _row(d, period, m2, nm2, w3, l4, m4, large):
    return dict(date=d, period=period, c1=nm2, c2=m2, c3=w3, c4=l4, c5=m4, c6=large)

D18, D19, D20, D21 = (date(2026, 5, n) for n in (18, 19, 20, 21))
SEED = [
    _row(D18, "8:00 AM – 10:00 AM", 21, 1, 7, 10, 25, 0),
    _row(D18, "10:00 AM – 12:30 PM", 24, 2, 7, 18, 22, 3),
    _row(D18, "12:30 PM – 3:00 PM", 21, 0, 4, 17, 22, 1),
    _row(D18, "3:00 PM – 6:00 PM", 20, 0, 5, 15, 9, 2),
    _row(D19, "8:00 AM – 10:00 AM", 46, 1, 10, 45, 32, 11),
    _row(D19, "10:00 AM – 12:00 PM", 15, 1, 5, 23, 12, 2),
    _row(D19, "12:00 PM – 3:00 PM", 12, 0, 8, 16, 8, 1),
    _row(D19, "3:00 PM – 5:00 PM", 15, 2, 5, 17, 2, 9),
    _row(D20, "8:00 AM – 10:00 AM", 48, 14, 2, 42, 43, 9),
    _row(D20, "10:00 AM – 12:00 PM", 14, 0, 2, 17, 10, 1),
    _row(D20, "12:00 PM – 3:00 PM", 21, 0, 4, 13, 15, 4),
    _row(D20, "3:00 PM – 6:00 PM", 28, 6, 12, 9, 11, 1),
    _row(D21, "10:00 AM – 12:00 PM", 28, 1, 9, 36, 14, 7),
    _row(D21, "12:00 PM – 3:00 PM", 25, 2, 3, 21, 10, 0),
    _row(D21, "3:00 PM – 6:00 PM", 14, 2, 6, 18, 9, 1),
]


class Command(BaseCommand):
    help = "Seed sample tally data and demo users (admin / encoder / viewer)."

    def handle(self, *args, **opts):
        if not TallyRecord.objects.exists():
            for row in SEED:
                TallyRecord(**row).save()
            self.stdout.write(f"Created {len(SEED)} tally records.")
        for username, role in [("admin", ROLE_ADMIN), ("encoder", ROLE_ENCODER), ("viewer", ROLE_VIEWER)]:
            if User.objects.filter(username=username).exists():
                continue
            pw = get_random_string(16)
            User.objects.create_user(username=username, password=pw, role=role)
            self.stdout.write(self.style.WARNING(f"  {username:8s} password: {pw}"))
        self.stdout.write(self.style.SUCCESS("Done. Store the passwords above – they are not shown again."))
