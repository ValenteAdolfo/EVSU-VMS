from django import forms

from .constants import VEHICLE_TYPES
from .models import TallyRecord, parse_period


class TallyRecordForm(forms.ModelForm):
    class Meta:
        model = TallyRecord
        fields = ["date", "period"] + [t.field for t in VEHICLE_TYPES]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "period": forms.TextInput(attrs={"placeholder": "e.g. 8:00 AM – 10:00 AM"}),
            **{t.field: forms.NumberInput(attrs={"min": 0, "max": 100000, "class": "count-input"})
               for t in VEHICLE_TYPES},
        }

    def clean_period(self):
        text, _ = parse_period(self.cleaned_data["period"])
        return text


class DashboardFilterForm(forms.Form):
    """Validates the ?type= query parameter against a fixed whitelist."""
    type = forms.ChoiceField(
        required=False,
        choices=[("all", "All")] + [(str(t.id), t.short) for t in VEHICLE_TYPES],
    )

    def selected_type_id(self):
        if not self.is_valid():
            return None
        v = self.cleaned_data.get("type") or "all"
        return None if v == "all" else int(v)


class LogFilterForm(forms.Form):
    """Validates the ?date= query parameter as a real date (never a raw string)."""
    date = forms.DateField(required=False)
