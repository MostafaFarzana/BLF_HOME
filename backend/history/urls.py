"""URL routing for History, Energy Analytics, and Dashboard endpoints."""
from django.urls import path

from .views import (
    DashboardSummaryView,
    EnergyDailyView,
    EnergyExportCSVView,
    EnergyMonthlyView,
    EnergySummaryView,
    HistoryExportCSVView,
    HistoryListView,
)

history_urlpatterns = [
    path("", HistoryListView.as_view(), name="history-list"),
    path("export-csv/", HistoryExportCSVView.as_view(), name="history-export-csv"),
]

energy_urlpatterns = [
    path("summary/", EnergySummaryView.as_view(), name="energy-summary"),
    path("daily/", EnergyDailyView.as_view(), name="energy-daily"),
    path("monthly/", EnergyMonthlyView.as_view(), name="energy-monthly"),
    path("export-csv/", EnergyExportCSVView.as_view(), name="energy-export-csv"),
]

dashboard_urlpatterns = [
    path("summary/", DashboardSummaryView.as_view(), name="dashboard-summary"),
]
