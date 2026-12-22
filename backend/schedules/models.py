"""
Schedule, ScheduleExecution, SmartRoutine, and RoutineAction models.
Normalized to 3NF with idempotency keys and indexes for reliable execution.
"""
from django.conf import settings
from django.db import models

from devices.models import Device


class Schedule(models.Model):
    """Time-based automation rule targeting a single user-owned device."""

    class Action(models.TextChoices):
        TURN_ON = "TURN_ON", "Turn On"
        TURN_OFF = "TURN_OFF", "Turn Off"
        TOGGLE = "TOGGLE", "Toggle Power"
        SET_STATE = "SET_STATE", "Set State"

    class Recurrence(models.TextChoices):
        ONCE = "ONCE", "Once"
        DAILY = "DAILY", "Daily"
        WEEKDAYS = "WEEKDAYS", "Weekdays (Mon-Fri)"
        WEEKENDS = "WEEKENDS", "Weekends (Sat-Sun)"
        WEEKLY = "WEEKLY", "Weekly (Custom Days)"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="schedules",
    )
    device = models.ForeignKey(
        Device,
        on_delete=models.CASCADE,
        related_name="schedules",
    )
    name = models.CharField(max_length=100)
    action = models.CharField(max_length=20, choices=Action.choices, default=Action.TURN_ON)
    action_parameters = models.JSONField(default=dict, blank=True)
    timezone = models.CharField(max_length=64, default="UTC")
    recurrence_type = models.CharField(
        max_length=15,
        choices=Recurrence.choices,
        default=Recurrence.DAILY,
    )
    days_of_week = models.JSONField(default=list, blank=True, help_text="List of ints 0 (Mon) - 6 (Sun) for WEEKLY")
    scheduled_time = models.TimeField()
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    is_enabled = models.BooleanField(default=True, db_index=True)
    next_execution_at = models.DateTimeField(null=True, blank=True, db_index=True)
    last_execution_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "schedules_schedule"
        ordering = ["next_execution_at", "name"]
        indexes = [
            models.Index(fields=["owner", "is_enabled"], name="idx_sched_owner_enabled"),
            models.Index(fields=["is_enabled", "next_execution_at"], name="idx_sched_due"),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.device.name} - {self.action})"


class ScheduleExecution(models.Model):
    """Idempotent execution audit record for each Schedule trigger."""

    class TriggeredBy(models.TextChoices):
        SCHEDULER = "SCHEDULER", "Scheduler"
        MANUAL = "MANUAL", "Manual Test"

    class Status(models.TextChoices):
        SUCCESS = "SUCCESS", "Success"
        FAILED = "FAILED", "Failed"
        SKIPPED = "SKIPPED", "Skipped"

    schedule = models.ForeignKey(
        Schedule,
        on_delete=models.CASCADE,
        related_name="executions",
    )
    execution_key = models.CharField(max_length=120, unique=True)
    triggered_by = models.CharField(max_length=15, choices=TriggeredBy.choices, default=TriggeredBy.SCHEDULER)
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=15, choices=Status.choices, db_index=True)
    result_details = models.TextField(blank=True, default="")
    previous_state = models.JSONField(null=True, blank=True)
    new_state = models.JSONField(null=True, blank=True)

    class Meta:
        db_table = "schedules_schedule_execution"
        ordering = ["-started_at"]
        indexes = [
            models.Index(fields=["schedule", "-started_at"], name="idx_sched_exec_sched_dt"),
            models.Index(fields=["status", "-started_at"], name="idx_sched_exec_status_dt"),
        ]

    def __str__(self) -> str:
        return f"{self.schedule.name} [{self.status}] ({self.execution_key})"


class SmartRoutine(models.Model):
    """Reusable multi-device scene/routine (e.g., 'Good Morning', 'Night Lockdown')."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="routines",
    )
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True, default="")
    icon = models.CharField(max_length=40, default="Sparkles")
    is_active = models.BooleanField(default=True, db_index=True)
    last_run_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "schedules_smart_routine"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["owner", "name"], name="uq_routine_owner_name"),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.owner.username})"


class RoutineAction(models.Model):
    """Ordered single-device action belonging to a SmartRoutine."""

    routine = models.ForeignKey(
        SmartRoutine,
        on_delete=models.CASCADE,
        related_name="actions",
    )
    device = models.ForeignKey(
        Device,
        on_delete=models.CASCADE,
        related_name="routine_actions",
    )
    order = models.PositiveIntegerField(default=0)
    action = models.CharField(
        max_length=20,
        choices=Schedule.Action.choices,
        default=Schedule.Action.TURN_ON,
    )
    action_parameters = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "schedules_routine_action"
        ordering = ["order", "id"]

    def __str__(self) -> str:
        return f"{self.routine.name} #{self.order}: {self.action} -> {self.device.name}"
