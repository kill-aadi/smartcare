"""Settings that only apply when SmartCare runs in Azure (v2), built from environment variables.

Each helper is a pure function of the environment so it can be tested without Azure. settings.py
applies the result; with none of these variables set, local `docker compose` behaves as in v1.
"""

from collections.abc import Mapping

from azure.identity import DefaultAzureCredential
from django.core.exceptions import ImproperlyConfigured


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


def _required(env: Mapping[str, str], name: str, why: str) -> str:
    value = env.get(name, "").strip()
    if not value:
        raise ImproperlyConfigured(f"{name} must be set when {why}.")
    return value


def database_settings(env: Mapping[str, str]) -> dict[str, object] | None:
    """Passwordless Postgres via the managed identity (`DB_AUTH=entra`); None keeps DATABASE_URL."""
    if env.get("DB_AUTH", "").strip().lower() != "entra":
        return None
    why = "DB_AUTH=entra"
    return {
        "ENGINE": "core.db.entra",
        "HOST": _required(env, "PGHOST", why),
        "NAME": _required(env, "PGDATABASE", why),
        "USER": _required(env, "PGUSER", why),
        "PORT": "5432",
        "OPTIONS": {"sslmode": "require"},
        # A fresh connection per request picks up a fresh token; no stale long-lived connections.
        "CONN_MAX_AGE": 0,
    }


def storage_settings(env: Mapping[str, str]) -> dict[str, object] | None:
    """Uploaded files in a private Blob container, read and written by the managed identity
    (`MEDIA_STORAGE=azure`). None keeps the local file system. Licence files stay private: Django
    streams them to admins through `storage.open`. Photos are sent as URLs signed for an hour."""
    if env.get("MEDIA_STORAGE", "").strip().lower() != "azure":
        return None
    return {
        "default": {
            "BACKEND": "storages.backends.azure_storage.AzureStorage",
            "OPTIONS": {
                "account_name": _required(env, "AZURE_STORAGE_ACCOUNT", "MEDIA_STORAGE=azure"),
                "azure_container": "media",
                "overwrite_files": False,
                # Photos go to the app as URLs: sign them (user-delegation SAS from the identity).
                "expiration_secs": 3600,
                "token_credential": DefaultAzureCredential(),
            },
        }
    }
