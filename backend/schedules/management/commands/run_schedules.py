"""
Management command to evaluate and execute due SmartHome schedules.
Usage:
  python manage.py run_schedules --once
  python manage.py run_schedules --loop --interval 30
"""
import time

from django.core.management.base import BaseCommand

from schedules.services import run_due_schedules


class Command(BaseCommand):
    help = "Evaluate and execute due SmartHome device schedules."

    def add_arguments(self, parser):
        parser.add_argument(
            "--once",
            action="store_true",
            help="Run a single evaluation pass and exit (recommended for cron/tests).",
        )
        parser.add_argument(
            "--loop",
            action="store_true",
            help="Continuously poll for due schedules at the specified interval.",
        )
        parser.add_argument(
            "--interval",
            type=int,
            default=30,
            help="Polling interval in seconds when using --loop (default: 30).",
        )

    def handle(self, *args, **options):
        run_loop = options["loop"] and not options["once"]
        interval = max(5, options["interval"])

        if not run_loop:
            summary = run_due_schedules()
            self.stdout.write(
                self.style.SUCCESS(
                    f"Schedule pass complete: evaluated={summary['evaluated']}, "
                    f"executed={summary['executed']}, skipped_dup={summary['duplicates_skipped']}, "
                    f"failed={summary['failed']}"
                )
            )
            return

        self.stdout.write(self.style.SUCCESS(f"Starting SmartHome schedule runner loop (interval={interval}s)..."))
        try:
            while True:
                summary = run_due_schedules()
                if summary["evaluated"] > 0:
                    self.stdout.write(
                        f"[{summary['checked_at']}] evaluated={summary['evaluated']} "
                        f"executed={summary['executed']} failed={summary['failed']}"
                    )
                time.sleep(interval)
        except KeyboardInterrupt:
            self.stdout.write(self.style.WARNING("Schedule runner stopped."))
