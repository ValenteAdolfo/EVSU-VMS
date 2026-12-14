from django.urls import path

from . import views

app_name = "monitoring"

urlpatterns = [
    path("", views.DashboardView.as_view(), name="dashboard"),
    path("log/", views.LogView.as_view(), name="log"),
    path("log/new/", views.RecordCreateView.as_view(), name="record_create"),
    path("log/<int:pk>/edit/", views.RecordUpdateView.as_view(), name="record_edit"),
    path("log/<int:pk>/delete/", views.record_delete, name="record_delete"),
    path("report/", views.ReportView.as_view(), name="report"),
]
