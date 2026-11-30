"""Numbers for the admin overview: counts and a zero-filled bookings-per-day series."""

import datetime as dt

from django.db.models import Count
from django.utils import timezone

from accounts.models import Role, User
from bookings.models import Booking, BookingStatus
from complaints.models import Complaint
from doctors.models import Doctor
from hospitals.models import ApprovalStatus, Hospital
from pharmacy.models import Pharmacy


def _not_cancelled():
    return Booking.objects.exclude(status=BookingStatus.CANCELLED)


def system_stats(*, today: dt.date | None = None) -> dict[str, int]:
    today = today or timezone.localdate()
    hospitals = dict(
        Hospital.objects.values_list("approval_status").annotate(n=Count("pk")).order_by()
    )
    return {
        "hospitals_approved": hospitals.get(ApprovalStatus.APPROVED, 0),
        "hospitals_pending": hospitals.get(ApprovalStatus.PENDING, 0),
        "doctors": Doctor.objects.count(),
        "pharmacies": Pharmacy.objects.count(),
        "patients": User.objects.filter(role=Role.PATIENT).count(),
        "bookings_today": _not_cancelled().filter(session__date=today).count(),
        "open_complaints": Complaint.objects.filter(replied_at__isnull=True).count(),
    }


def bookings_per_day(*, days: int = 14, today: dt.date) -> list[tuple[dt.date, int]]:
    """Non-cancelled bookings per session date for the ``days`` days ending today, oldest first."""
    start = today - dt.timedelta(days=days - 1)
    counts = dict(
        _not_cancelled()
        .filter(session__date__range=(start, today))
        .values_list("session__date")
        .annotate(n=Count("pk"))
        .order_by()
    )
    return [(day, counts.get(day, 0)) for day in (start + dt.timedelta(n) for n in range(days))]
