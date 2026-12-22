from django.contrib import admin

from .models import RoutineAction, Schedule, ScheduleExecution, SmartRoutine


@admin.register(Schedule)
class ScheduleAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "device", "action", "recurrence_type", "scheduled_time", "is_enabled", "next_execution_at")
    list_filter = ("recurrence_type", "action", "is_enabled")


@admin.register(ScheduleExecution)
class ScheduleExecutionAdmin(admin.ModelAdmin):
    list_display = ("schedule", "execution_key", "triggered_by", "status", "started_at")
    list_filter = ("triggered_by", "status")


class RoutineActionInline(admin.TabularInline):
    model = RoutineAction
    extra = 1


@admin.register(SmartRoutine)
class SmartRoutineAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "is_active", "last_run_at")
    inlines = [RoutineActionInline]
