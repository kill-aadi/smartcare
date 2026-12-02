from django.conf import settings

# The accounts `manage.py seed_demo` creates (all fictional, password demo-pass-123).
DEMO_ACCOUNTS = [
    ("admin@smartcare.test", "Admin", "shield-check"),
    ("hospital@smartcare.test", "Hospital", "hospital"),
    ("doctor@smartcare.test", "Doctor", "stethoscope"),
    ("pharmacy@smartcare.test", "Pharmacy", "pill"),
]


def demo(request):
    """Demo helpers for the public pages, only in development (DEBUG), never in production."""
    if not settings.DEBUG:
        return {"demo_mode": False}
    return {"demo_mode": True, "demo_accounts": DEMO_ACCOUNTS}
