import re
from datetime import datetime

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator
from django.db import models

from .constants import VEHICLE_TYPES

_PERIOD_RE = re.compile(
    r"^\s*(\d{1,2}:\d{2})\s*(AM|PM)\s*[-–—]\s*(\d{1,2}:\d{2})\s*(AM|PM)\s*$", re.IGNORECASE
)


def parse_period(value):
    """Return (normalised_text, start_time) or raise ValidationError.

    Accepts e.g. "8:00 AM - 10:00 AM" and stores it as "8:00 AM – 10:00 AM".
    Strict whitelist pattern: anything else is rejected before it reaches the DB.
    """
    m = _PERIOD_RE.match(value or "")
    if not m:
        raise ValidationError("Use the format “8:00 AM – 10:00 AM”.", code="bad_period")
    t1, ap1, t2, ap2 = m.groups()
    try:
        start = datetime.strptime(f"{t1} {ap1.upper()}", "%I:%M %p").time()
        datetime.strptime(f"{t2} {ap2.upper()}", "%I:%M %p")
    except ValueError:
        raise ValidationError("That is not a valid time.", code="bad_time")
    return f"{t1} {ap1.upper()} – {t2} {ap2.upper()}", start


def validate_period(value):
    parse_period(value)


_count = dict(default=0, validators=[MaxValueValidator(100000)])


class TallyRecord(models.Model):
    date = models.DateField(db_index=True)
    period = models.CharField(max_length=40, validators=[validate_period])
    start_time = models.TimeField(editable=False, null=True)

    c1 = models.PositiveIntegerField("2 Wheeled Non-Motorized", **_count)
    c2 = models.PositiveIntegerField("2 Wheeled Motorized", **_count)
    c3 = models.PositiveIntegerField("3 Wheel", **_count)
    c4 = models.PositiveIntegerField("4 Wheel Light", **_count)
    c5 = models.PositiveIntegerField("4 Wheel Medium", **_count)
    c6 = models.PositiveIntegerField("4 and Up Wheel Large", **_count)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, editable=False,
        on_delete=models.SET_NULL, related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["date", "start_time", "id"]
        indexes = [models.Index(fields=["date", "start_time"], name="tally_date_start_idx")]
        permissions = [("export_report", "Can export dashboard and tally PDF reports")]

    def __str__(self):
        return f"{self.date} {self.period}"

    def save(self, *args, **kwargs):
        self.period, self.start_time = parse_period(self.period)
        super().save(*args, **kwargs)

    # ── derived values ──
    def count_for(self, vtype):
        return getattr(self, vtype.field)

    @property
    def cells(self):
        return [(t, getattr(self, t.field)) for t in VEHICLE_TYPES]

    @property
    def total_vehicles(self):
        return sum(getattr(self, t.field) for t in VEHICLE_TYPES)

    @property
    def co2_grams(self):
        return sum(getattr(self, t.field) * t.co2 for t in VEHICLE_TYPES)
