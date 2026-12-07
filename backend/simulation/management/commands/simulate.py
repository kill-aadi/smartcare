"""Play clinic days with synthetic patients and print what a hospital would want to know.

    python manage.py simulate                                  # 3 days, default settings
    python manage.py simulate --set seats=30 --compare         # what-if against the baseline
    python manage.py simulate --out report.md                  # also write Markdown
    python manage.py simulate --watch                          # play today's queues live

Everything goes through SmartCare's real service functions. The run is rolled back unless
--keep is given, so trying what-ifs never changes the database.
"""

import datetime as dt
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from doctors.models import Doctor
from simulation.engine import IST, Event, refresh_planner_stats, run
from simulation.report import render
from simulation.world import SimSettings

MAX_DAYS = 14
FIRST_FREE_DAY = 3  # the demo's own sessions cover today and the next two days
DEFAULT_DAYS = 3
NO_DOCTORS = "No doctors to simulate. Run `python manage.py seed_demo` first."
DEMO_DOCTOR = "doctor@smartcare.test"  # its live queue is part of the hand-crafted demo


class Command(BaseCommand):
    help = "Simulate clinic days with synthetic patients and report business findings."

    def add_arguments(self, parser):
        parser.add_argument(
            "--days", type=int, help=f"Days to play (1-{MAX_DAYS}, default {DEFAULT_DAYS})."
        )
        parser.add_argument(
            "--start",
            type=dt.date.fromisoformat,
            help="First day (YYYY-MM-DD). Default: 3 days from today, after the demo sessions.",
        )
        parser.add_argument(
            "--seed", type=int, default=7, help="Random seed (same seed, same run)."
        )
        parser.add_argument(
            "--set",
            action="append",
            default=[],
            metavar="KEY=VALUE",
            help="Change a setting, e.g. seats=30 or no_show_rate=0.05. Repeatable.",
        )
        parser.add_argument(
            "--compare", action="store_true", help="Run the baseline too and show both."
        )
        parser.add_argument("--out", type=Path, help="Also write the report as Markdown here.")
        parser.add_argument(
            "--keep",
            action="store_true",
            help="Keep the simulated data. Synthetic patients then hold seats in those sessions "
            "(dated in the future by default); `seed_demo --flush` removes them.",
        )
        parser.add_argument(
            "--watch",
            action="store_true",
            help="Play today's open sessions live (kept), so the dashboards move.",
        )
        parser.add_argument(
            "--minutes", type=int, default=240, help="Watch mode: simulated minutes to play."
        )
        parser.add_argument(
            "--pace",
            type=float,
            default=2.0,
            help="Watch mode: real seconds per simulated minute (default 2).",
        )

    def handle(self, *args, days, start, seed, set, compare, out, keep, watch, **options):
        if watch:
            used = [
                flag
                for flag, value in [
                    ("--set", set),
                    ("--compare", compare),
                    ("--keep", keep),
                    ("--days", days),
                    ("--start", start),
                ]
                if value
            ]
            if used:
                raise CommandError(f"{', '.join(used)} isn't used with --watch.")
            return self._watch(seed, options["minutes"], options["pace"], out)
        days = days if days is not None else DEFAULT_DAYS
        if not 1 <= days <= MAX_DAYS:
            raise CommandError(f"--days must be from 1 to {MAX_DAYS}.")
        if compare and not set:
            raise CommandError("--compare needs at least one --set to compare against.")
        if compare and keep:
            raise CommandError("--compare can't be combined with --keep: which run would you keep?")
        try:
            variant = SimSettings().with_overrides(set)
        except ValueError as exc:
            raise CommandError(str(exc)) from None
        doctors = list(
            Doctor.objects.visible_to_patients()
            .exclude(user__email=DEMO_DOCTOR)
            .select_related("hospital", "specialization")
            .order_by("pk")
        )
        if not doctors:
            raise CommandError(NO_DOCTORS)

        first = start or timezone.localdate() + dt.timedelta(days=FIRST_FREE_DAY)
        window = [first + dt.timedelta(days=n) for n in range(days)]

        def play(settings):
            with transaction.atomic():
                result = run(doctors=doctors, days=window, settings=settings, seed=seed)
                if not keep:
                    transaction.set_rollback(True)
            if not keep:
                refresh_planner_stats()
            return result

        if compare:
            report_args = (play(SimSettings()),), {"variant": play(variant)}
        else:
            report_args = (play(variant),), {}
        self.stdout.write(render(*report_args[0], **report_args[1]))
        if out:
            out.write_text(render(*report_args[0], **report_args[1], markdown=True))
            self.stdout.write(f"Markdown report written to {out}")
        if keep:
            self.stdout.write(
                self.style.WARNING(
                    f"Kept the simulated data for {window[0]} to {window[-1]} (--keep): synthetic "
                    "patients now hold seats in those sessions, with timestamps on those dates. "
                    "Run `python manage.py seed_demo --flush` to remove them."
                )
            )

    def _watch(self, seed, minutes, pace, out):
        now = timezone.now()
        doctors = list(
            Doctor.objects.visible_to_patients()
            .exclude(user__email=DEMO_DOCTOR)
            .filter(sessions__date=now.astimezone(IST).date())
            .select_related("hospital", "specialization")
            .distinct()
            .order_by("pk")
        )
        if not doctors:
            raise CommandError(NO_DOCTORS)
        live_ends = [
            s.ends_at()
            for d in doctors
            for s in d.sessions.filter(date=now.astimezone(IST).date())
            if s.starts_at() <= now < s.ends_at()
        ]
        if not live_ends:
            raise CommandError(
                "No session is open right now (sessions run 08:00-22:00 IST). Try again then."
            )
        end = min(now + dt.timedelta(minutes=minutes), max(live_ends))
        self.stdout.write(f"Watching until {end.astimezone(IST):%H:%M} (Ctrl+C to stop).")

        def show(event: Event):
            detail = f" token {event.data['token']}" if "token" in event.data else ""
            what = event.kind.replace("_", " ")
            self.stdout.write(
                f"{event.at.astimezone(IST):%H:%M}  {event.session_key}  {what}{detail}"
                f"  ({event.patient})"
            )

        result = run(
            doctors=doctors,
            days=[now.astimezone(IST).date()],
            settings=SimSettings(),
            seed=seed,
            start=now,
            end=end,
            pace=pace,
            on_event=show,
        )
        self.stdout.write(render(result))
        if out:
            out.write_text(render(result, markdown=True))
