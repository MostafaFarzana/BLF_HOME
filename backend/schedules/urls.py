"""URL routing for Schedules and Smart Routines."""
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import RunDueSchedulesView, ScheduleExecutionListView, ScheduleViewSet, SmartRoutineViewSet

schedule_router = DefaultRouter()
schedule_router.register(r"", ScheduleViewSet, basename="schedule")

routine_router = DefaultRouter()
routine_router.register(r"", SmartRoutineViewSet, basename="routine")

schedule_urlpatterns = [
    path("executions/", ScheduleExecutionListView.as_view(), name="schedule-executions"),
    path("run-due/", RunDueSchedulesView.as_view(), name="schedule-run-due"),
    path("", include(schedule_router.urls)),
]

routine_urlpatterns = [
    path("", include(routine_router.urls)),
]
