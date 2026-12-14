from itertools import groupby

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, TemplateView, UpdateView
from django.contrib.auth.decorators import login_required, permission_required

from . import services
from .constants import DISTANCE_KM, TYPE_BY_ID, VEHICLE_TYPES
from .forms import DashboardFilterForm, LogFilterForm, TallyRecordForm
from .models import TallyRecord


class DashboardView(PermissionRequiredMixin, TemplateView):
    permission_required = "monitoring.view_tallyrecord"
    template_name = "monitoring/dashboard.html"
    extra_context = {"nav": "dashboard"}

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        form = DashboardFilterForm(self.request.GET)
        tid = form.selected_type_id()
        vtype = TYPE_BY_ID.get(tid)

        days = services.per_day(tid)
        totals = services.type_totals()
        all_vehicles = sum(r["total"] for r in totals)
        all_co2 = sum(r["co2"] for r in totals)
        if vtype:
            grand_v = next(r["total"] for r in totals if r["type"].id == tid)
            grand_co2 = grand_v * vtype.co2
        else:
            grand_v, grand_co2 = all_vehicles, all_co2

        max_total = max([r["total"] for r in totals] + [1])
        for r in totals:
            r["pct"] = round(r["total"] / max_total * 100)

        # Chart payloads are rendered with {{ chart|json_script }} (safe, no inline interpolation).
        per_type = {t.id: [d["counts"][t.id] for d in days] for t in VEHICLE_TYPES}
        if vtype:
            datasets = [{"label": vtype.name, "color": vtype.color, "data": per_type[tid]}]
        else:
            datasets = [{"label": t.name, "color": t.color, "data": per_type[t.id]}
                        for t in VEHICLE_TYPES]
        chart = {
            "labels": [d["label"] for d in days],
            "stacked": vtype is None,
            "datasets": datasets,
            "co2": [d["co2"] for d in days],
        }
        n_days = len(days)
        ctx.update(
            chart=chart, vtype=vtype, selected=str(tid) if tid else "all",
            types=VEHICLE_TYPES, totals=totals, distance=DISTANCE_KM,
            grand_v=grand_v, grand_co2=grand_co2,
            avg_day=round(grand_v / n_days) if n_days else 0,
            n_days=n_days, n_records=TallyRecord.objects.count(),
        )
        return ctx


class LogView(PermissionRequiredMixin, View):
    permission_required = "monitoring.view_tallyrecord"

    def get(self, request):
        form = LogFilterForm(request.GET)
        qs = TallyRecord.objects.all()
        selected = form.cleaned_data.get("date") if form.is_valid() else None
        if selected:
            qs = qs.filter(date=selected)             # bound parameter via ORM
        records = list(qs)

        days = []
        for d, grp in groupby(records, key=lambda r: r.date):
            grp = list(grp)
            days.append({
                "date": d, "label": services.day_label(d), "records": grp,
                "vehicles": sum(r.total_vehicles for r in grp),
                "co2": sum(r.co2_grams for r in grp),
            })
        col_totals = [(t, sum(r.count_for(t) for r in records)) for t in VEHICLE_TYPES]
        all_dates = TallyRecord.objects.order_by().values_list("date", flat=True).distinct().order_by("date")
        return render(request, "monitoring/log.html", {
            "days": days, "types": VEHICLE_TYPES, "col_totals": col_totals,
            "grand_v": sum(r.total_vehicles for r in records),
            "grand_co2": sum(r.co2_grams for r in records),
            "n_records": len(records),
            "date_options": [(d.isoformat(), services.day_label(d)) for d in all_dates],
            "selected": selected.isoformat() if selected else "", "nav": "log",
        })


class RecordCreateView(PermissionRequiredMixin, CreateView):
    permission_required = "monitoring.add_tallyrecord"
    form_class = TallyRecordForm
    template_name = "monitoring/record_form.html"
    success_url = reverse_lazy("monitoring:log")

    def get_initial(self):
        return {"date": timezone.localdate()}

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        messages.success(self.request, "Record saved.")
        return super().form_valid(form)

    def get_context_data(self, **kw):
        return super().get_context_data(is_edit=False, types=VEHICLE_TYPES, nav="log", **kw)


class RecordUpdateView(PermissionRequiredMixin, UpdateView):
    permission_required = "monitoring.change_tallyrecord"
    model = TallyRecord
    form_class = TallyRecordForm
    template_name = "monitoring/record_form.html"
    success_url = reverse_lazy("monitoring:log")

    def form_valid(self, form):
        messages.success(self.request, "Record updated.")
        return super().form_valid(form)

    def get_context_data(self, **kw):
        return super().get_context_data(is_edit=True, types=VEHICLE_TYPES, nav="log", **kw)


@login_required
@permission_required("monitoring.delete_tallyrecord", raise_exception=True)
@require_POST
def record_delete(request, pk):
    get_object_or_404(TallyRecord, pk=pk).delete()
    messages.success(request, "Record deleted.")
    return redirect("monitoring:log")


class ReportView(PermissionRequiredMixin, TemplateView):
    """Print-optimised two-page report (use the browser's “Save as PDF”)."""
    permission_required = "monitoring.export_report"
    template_name = "monitoring/report.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        records = list(TallyRecord.objects.all())
        totals = services.type_totals()
        grand_v = sum(r["total"] for r in totals)
        grand_co2 = sum(r["co2"] for r in totals)
        days = []
        for d, grp in groupby(records, key=lambda r: r.date):
            grp = list(grp)
            days.append({"label": services.day_label(d), "records": grp,
                         "vehicles": sum(r.total_vehicles for r in grp),
                         "co2": sum(r.co2_grams for r in grp)})
        for r in totals:
            r["share"] = round(r["total"] / max(grand_v, 1) * 100)
        dates = sorted({r.date for r in records})
        ctx.update(
            totals=totals, days=days, types=VEHICLE_TYPES, distance=DISTANCE_KM,
            grand_v=grand_v, grand_co2=grand_co2, n_records=len(records), n_days=len(dates),
            avg_day=round(grand_v / len(dates)) if dates else 0,
            period=(f"{dates[0]:%B} {dates[0].day}, {dates[0].year} – "
                    f"{dates[-1]:%B} {dates[-1].day}, {dates[-1].year}") if dates else "No data",
            generated=timezone.localtime().strftime("%b %d, %Y, %I:%M %p"),
            col_totals=[(t, sum(r.count_for(t) for r in records)) for t in VEHICLE_TYPES],
        )
        return ctx
