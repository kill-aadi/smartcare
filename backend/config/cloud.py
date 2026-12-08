"""Settings that only apply when SmartCare runs in Azure (v2), built from environment variables.

Each helper is a pure function of the environment so it can be tested without Azure. settings.py
applies the result; with none of these variables set, local `docker compose` behaves as in v1.
"""

from collections.abc import Mapping


def _flag(env: Mapping[str, str], name: str) -> bool:
    return env.get(name, "").strip().lower() in {"1", "true", "yes", "on"}


def security_settings(env: Mapping[str, str]) -> dict[str, object]:
    """HTTPS behind the Container Apps ingress (`HTTPS=true`)."""
    if not _flag(env, "HTTPS"):
        return {}
    hosts = [h.strip() for h in env.get("ALLOWED_HOSTS", "").split(",") if h.strip()]
    return {
        # The ingress terminates TLS and forwards plain HTTP with X-Forwarded-Proto.
        "SECURE_PROXY_SSL_HEADER": ("HTTP_X_FORWARDED_PROTO", "https"),
        "SESSION_COOKIE_SECURE": True,
        "CSRF_COOKIE_SECURE": True,
        "SECURE_HSTS_SECONDS": 3600,
        "SECURE_HSTS_INCLUDE_SUBDOMAINS": True,
        "CSRF_TRUSTED_ORIGINS": [f"https://{h}" for h in hosts],
        # Container Apps ingress redirects to HTTPS; probes inside the environment use plain HTTP,
        # so Django must not redirect them (SECURE_SSL_REDIRECT stays off): W008.
        # The app lives on Azure's shared azurecontainerapps.io domain, which can't join the HSTS
        # preload list: W021.
        "SILENCED_SYSTEM_CHECKS": ["security.W008", "security.W021"],
    }
