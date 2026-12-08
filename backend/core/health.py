from django.conf import settings
from django.http import JsonResponse


class HealthCheckMiddleware:
    """Answer `GET /healthz` before anything checks the Host header or touches the database.

    Azure Container Apps probes call each replica by its internal IP, which isn't in ALLOWED_HOSTS,
    and a liveness check must not fail just because the database is slow to wake. It goes first in
    MIDDLEWARE.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path == "/healthz" and request.method in ("GET", "HEAD"):
            return JsonResponse({"status": "ok", "version": settings.APP_VERSION})
        return self.get_response(request)
