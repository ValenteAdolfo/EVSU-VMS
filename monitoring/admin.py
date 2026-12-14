from django.contrib import admin

from .models import TallyRecord


@admin.register(TallyRecord)
class TallyRecordAdmin(admin.ModelAdmin):
    list_display = ("date", "period", "created_by")
    list_filter = ("date",)
