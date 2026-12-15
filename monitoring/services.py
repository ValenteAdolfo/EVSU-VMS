"""Aggregations for the dashboard / reports.

Everything here goes through the ORM or parameterised SQL – user input is never
concatenated into a query string.
"""
from django.db import connection
from django.db.models import Sum

from .constants import TYPE_BY_ID, VEHICLE_TYPES
from .models import TallyRecord


def fmt_co2(g):
    g = int(g)
    if g == 0:
        return "0 g"
    if g >= 1_000_000:
        return f"{g / 1_000_000:.2f} t"
    if g >= 1000:
        return f"{g / 1000:.2f} kg"
    return f"{g} g"


def day_label(d):
    return f"{d:%A, %B} {d.day}"


def type_totals():
    agg = TallyRecord.objects.aggregate(**{t.agg: Sum(t.field) for t in VEHICLE_TYPES})
    rows = []
    for t in VEHICLE_TYPES:
        total = agg[t.agg] or 0
        rows.append({"type": t, "total": total, "co2": total * t.co2})
    return rows


def per_day(type_id=None):
    """List of {date, label, counts{id: n}, vehicles, co2} ordered by date."""
    qs = (TallyRecord.objects.order_by().values("date")
          .annotate(**{t.agg: Sum(t.field) for t in VEHICLE_TYPES}).order_by("date"))
    days = []
    for row in qs:
        counts = {t.id: row[t.agg] or 0 for t in VEHICLE_TYPES}
        if type_id:
            vehicles, co2 = counts[type_id], counts[type_id] * TYPE_BY_ID[type_id].co2
        else:
            vehicles = sum(counts.values())
            co2 = sum(counts[t.id] * t.co2 for t in VEHICLE_TYPES)
        days.append({"date": row["date"], "label": day_label(row["date"]),
                     "counts": counts, "vehicles": vehicles, "co2": co2})
    return days


def daily_totals_raw(date_from, date_to):
    """Reference pattern for when hand-written SQL is unavoidable.

    * the table/column names come from model metadata (trusted, not user input)
    * every *value* is passed as a bound parameter (%s) – the DB driver escapes it,
      so input such as "2026-05-18' OR '1'='1" is just an invalid date string.
    """
    table = connection.ops.quote_name(TallyRecord._meta.db_table)
    cols = ", ".join(f"SUM({connection.ops.quote_name(t.field)})" for t in VEHICLE_TYPES)
    sql = (f"SELECT {connection.ops.quote_name('date')}, {cols} FROM {table} "
           f"WHERE {connection.ops.quote_name('date')} BETWEEN %s AND %s "
           f"GROUP BY {connection.ops.quote_name('date')} "
           f"ORDER BY {connection.ops.quote_name('date')}")
    with connection.cursor() as cur:
        cur.execute(sql, [date_from, date_to])
        return list(cur.fetchall())
