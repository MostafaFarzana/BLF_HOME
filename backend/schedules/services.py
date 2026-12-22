"""
Independent, Idempotent Scheduling & Smart Routine Execution Engine.

Supports:
- Timezone-aware next_execution_at calculation for ONCE, DAILY, WEEKDAYS, WEEKENDS, WEEKLY
- Idempotent execution_key preventing duplicate execution across retries/workers
- Graceful handling of disabled, expired, or simulated OFFLINE devices
"""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.db import IntegrityError, transaction
from django.utils import timezone

from devices.services import DeviceControlError, apply_device_control
from users.models import Notification, UserSettings

from .models import Schedule, ScheduleExecution, SmartRoutine


def _get_zone(tz_name: str) -> ZoneInfo:
    try:
        return ZoneInfo(tz_name or "UTC")
    except Exception:
        return ZoneInfo("UTC")


def _matches_recurrence(candidate_date, recurrence_type: str, days_of_week: list) -> bool:
    weekday = candidate_date.weekday()  # 0=Mon .. 6=Sun
    if recurrence_type == Schedule.Recurrence.ONCE:
        return True
    if recurrence_type == Schedule.Recurrence.DAILY:
        return True
    if recurrence_type == Schedule.Recurrence.WEEKDAYS:
        return weekday < 5
    if recurrence_type == Schedule.Recurrence.WEEKENDS:
        return weekday >= 5
    if recurrence_type == Schedule.Recurrence.WEEKLY:
        allowed = {int(d) for d in (days_of_week or []) if isinstance(d, (int, str)) and str(d).isdigit()}
        return weekday in allowed
    return False


def compute_next_execution(schedule: Schedule, reference_dt=None):
    """
    Compute the next UTC timezone-aware execution datetime for a schedule.
    Returns None if disabled, expired, or no valid upcoming slot exists.
    """
    if not schedule.is_enabled:
        return None

    tz = _get_zone(schedule.timezone)
    now_utc = reference_dt or timezone.now()
    now_local = now_utc.astimezone(tz)

    start_date = schedule.start_date
    end_date = schedule.end_date
    if end_date and now_local.date() > end_date:
        return None

    # Begin searching from max(today_local, start_date)
    search_date = max(now_local.date(), start_date)

    # Search up to 366 days ahead
    for offset in range(367):
        candidate_date = search_date + timedelta(days=offset)
        if end_date and candidate_date > end_date:
            return None
        if not _matches_recurrence(candidate_date, schedule.recurrence_type, schedule.days_of_week):
            continue
        candidate_local = datetime.combine(candidate_date, schedule.scheduled_time, tzinfo=tz)
        if candidate_local > now_local:
            return candidate_local.astimezone(ZoneInfo("UTC"))

    return None


def _build_control_payload(action: str, action_parameters: dict | None) -> dict:
    params = dict(action_parameters or {})
    if action == Schedule.Action.TURN_ON:
        params["is_on"] = True
    elif action == Schedule.Action.TURN_OFF:
        params["is_on"] = False
    elif action == Schedule.Action.TOGGLE:
        params["toggle"] = True
    # SET_STATE passes params directly
    return params


def execute_schedule(
    schedule: Schedule,
    triggered_by: str = ScheduleExecution.TriggeredBy.SCHEDULER,
    actor=None,
    execution_key: str | None = None,
    slot_dt=None,
) -> tuple[ScheduleExecution, bool]:
    """
    Execute a single schedule idempotently.
    Returns (ScheduleExecution, created_bool). If execution_key already exists,
    returns the existing execution record and False without re-running the device command.
    """
    now = timezone.now()
    ref_slot = slot_dt or schedule.next_execution_at or now

    if not execution_key:
        if triggered_by == ScheduleExecution.TriggeredBy.MANUAL:
            # Minute-bucketed idempotency key for manual clicks within the same slot or caller-supplied key
            slot_iso = now.strftime("%Y-%m-%dT%H:%M:%S")
            execution_key = f"sched:{schedule.id}:manual:{slot_iso}"
        else:
            slot_iso = ref_slot.strftime("%Y-%m-%dT%H:%M")
            execution_key = f"sched:{schedule.id}:{slot_iso}"

    # Fast idempotency check
    existing = ScheduleExecution.objects.filter(execution_key=execution_key).first()
    if existing:
        return existing, False

    owner = schedule.owner
    acting_user = actor or owner

    # Skip disabled schedules when triggered by the scheduler
    if triggered_by == ScheduleExecution.TriggeredBy.SCHEDULER and not schedule.is_enabled:
        try:
            execution = ScheduleExecution.objects.create(
                schedule=schedule,
                execution_key=execution_key,
                triggered_by=triggered_by,
                completed_at=now,
                status=ScheduleExecution.Status.SKIPPED,
                result_details="Skipped because schedule is disabled.",
            )
            return execution, True
        except IntegrityError:
            return ScheduleExecution.objects.get(execution_key=execution_key), False

    # Skip expired schedules
    tz = _get_zone(schedule.timezone)
    today_local = now.astimezone(tz).date()
    if schedule.end_date and today_local > schedule.end_date:
        schedule.is_enabled = False
        schedule.next_execution_at = None
        schedule.save(update_fields=["is_enabled", "next_execution_at", "updated_at"])
        try:
            execution = ScheduleExecution.objects.create(
                schedule=schedule,
                execution_key=execution_key,
                triggered_by=triggered_by,
                completed_at=now,
                status=ScheduleExecution.Status.SKIPPED,
                result_details=f"Skipped because schedule expired on {schedule.end_date}.",
            )
            return execution, True
        except IntegrityError:
            return ScheduleExecution.objects.get(execution_key=execution_key), False

    payload = _build_control_payload(schedule.action, schedule.action_parameters)
    prev_state = None
    new_state = None
    exec_status = ScheduleExecution.Status.SUCCESS
    details = ""

    with transaction.atomic():
        # Claim idempotency slot first so concurrent workers cannot double-execute
        try:
            execution = ScheduleExecution.objects.create(
                schedule=schedule,
                execution_key=execution_key,
                triggered_by=triggered_by,
                status=ScheduleExecution.Status.SKIPPED,
                result_details="In progress",
            )
        except IntegrityError:
            return ScheduleExecution.objects.get(execution_key=execution_key), False

        try:
            result = apply_device_control(
                device=schedule.device,
                actor=acting_user,
                payload=payload,
                source="SCHEDULE",
                action_label=f"SCHEDULE_{schedule.action}",
                energy_source="SCHEDULED_RUN",
            )
            prev_state = result["previous_state"]
            new_state = result["new_state"]
            exec_status = ScheduleExecution.Status.SUCCESS
            details = f"Executed {schedule.action} on '{schedule.device.name}' successfully."
        except DeviceControlError as exc:
            exec_status = ScheduleExecution.Status.FAILED
            details = exc.message

        execution.completed_at = timezone.now()
        execution.status = exec_status
        execution.result_details = details
        execution.previous_state = prev_state
        execution.new_state = new_state
        execution.save(
            update_fields=["completed_at", "status", "result_details", "previous_state", "new_state"]
        )

        # Advance schedule metadata when executed by scheduler
        schedule.last_execution_at = now
        if triggered_by == ScheduleExecution.TriggeredBy.SCHEDULER:
            if schedule.recurrence_type == Schedule.Recurrence.ONCE:
                schedule.is_enabled = False
                schedule.next_execution_at = None
            else:
                schedule.next_execution_at = compute_next_execution(schedule, reference_dt=now + timedelta(seconds=1))
            schedule.save(update_fields=["last_execution_at", "is_enabled", "next_execution_at", "updated_at"])
        else:
            schedule.save(update_fields=["last_execution_at", "updated_at"])

        # Notify user if enabled
        user_settings = UserSettings.objects.filter(user=owner).first()
        if not user_settings or user_settings.notify_schedule_runs:
            Notification.objects.create(
                user=owner,
                title=f"Schedule '{schedule.name}' {exec_status.title()}",
                message=details,
                level=Notification.Level.SUCCESS if exec_status == "SUCCESS" else Notification.Level.WARNING,
                category=Notification.Category.SCHEDULE,
            )

    return execution, True


def run_due_schedules(now=None) -> dict:
    """Evaluate and execute all enabled schedules whose next_execution_at <= now."""
    current = now or timezone.now()
    due_qs = (
        Schedule.objects.filter(is_enabled=True, next_execution_at__lte=current)
        .select_related("owner", "device", "device__room", "device__room__owner")
        .order_by("next_execution_at")
    )

    summary = {"checked_at": current.isoformat(), "evaluated": 0, "executed": 0, "duplicates_skipped": 0, "failed": 0}
    for schedule in due_qs:
        summary["evaluated"] += 1
        execution, created = execute_schedule(
            schedule=schedule,
            triggered_by=ScheduleExecution.TriggeredBy.SCHEDULER,
            slot_dt=schedule.next_execution_at,
        )
        if not created:
            summary["duplicates_skipped"] += 1
        elif execution.status == ScheduleExecution.Status.FAILED:
            summary["failed"] += 1
        else:
            summary["executed"] += 1

    return summary


def execute_routine(routine: SmartRoutine, actor) -> dict:
    """Execute all ordered actions inside a SmartRoutine."""
    results = []
    succeeded = 0
    failed = 0

    for item in routine.actions.select_related("device", "device__room", "device__room__owner").order_by("order", "id"):
        if item.device.room.owner_id != routine.owner_id:
            failed += 1
            results.append(
                {
                    "device_id": item.device_id,
                    "device_name": item.device.name,
                    "status": "FAILED",
                    "detail": "Device does not belong to routine owner.",
                }
            )
            continue

        payload = _build_control_payload(item.action, item.action_parameters)
        try:
            apply_device_control(
                device=item.device,
                actor=actor,
                payload=payload,
                source="ROUTINE",
                action_label=f"ROUTINE_{item.action}",
            )
            succeeded += 1
            results.append(
                {
                    "device_id": item.device_id,
                    "device_name": item.device.name,
                    "action": item.action,
                    "status": "SUCCESS",
                }
            )
        except DeviceControlError as exc:
            failed += 1
            results.append(
                {
                    "device_id": item.device_id,
                    "device_name": item.device.name,
                    "action": item.action,
                    "status": "FAILED",
                    "detail": exc.message,
                }
            )

    routine.last_run_at = timezone.now()
    routine.save(update_fields=["last_run_at", "updated_at"])

    Notification.objects.create(
        user=routine.owner,
        title=f"Routine '{routine.name}' Executed",
        message=f"Completed {succeeded} action(s), {failed} failed.",
        level=Notification.Level.SUCCESS if failed == 0 else Notification.Level.WARNING,
        category=Notification.Category.SCHEDULE,
    )

    return {
        "routine_id": routine.id,
        "routine_name": routine.name,
        "summary": {"total": succeeded + failed, "succeeded": succeeded, "failed": failed},
        "results": results,
    }
