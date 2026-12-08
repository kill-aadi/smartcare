import pytest
from django.core.exceptions import ImproperlyConfigured

from config import cloud
from config.cloud import database_settings, security_settings, storage_settings


def test_security_settings_off_by_default():
    assert security_settings({}) == {}


def test_security_settings_https():
    result = security_settings({"HTTPS": "true", "ALLOWED_HOSTS": "a.example,b.example"})

    assert result["CSRF_TRUSTED_ORIGINS"] == ["https://a.example", "https://b.example"]
    assert result["SECURE_PROXY_SSL_HEADER"] == ("HTTP_X_FORWARDED_PROTO", "https")
    assert result["SESSION_COOKIE_SECURE"] is True
    assert result["CSRF_COOKIE_SECURE"] is True
    assert result["SECURE_HSTS_SECONDS"] == 3600
    assert result["SECURE_HSTS_INCLUDE_SUBDOMAINS"] is True
    # W008: Container Apps ingress redirects to HTTPS; probes inside the environment use plain HTTP.
    # W021: the app lives on Azure's shared azurecontainerapps.io domain, which can't be preloaded.
    assert result["SILENCED_SYSTEM_CHECKS"] == ["security.W008", "security.W021"]


ENTRA_ENV = {
    "DB_AUTH": "entra",
    "PGHOST": "db.example",
    "PGDATABASE": "smartcare",
    "PGUSER": "id-web",
}


def test_database_settings_default_is_none():
    assert database_settings({}) is None


def test_database_settings_entra():
    assert database_settings(ENTRA_ENV) == {
        "ENGINE": "core.db.entra",
        "HOST": "db.example",
        "NAME": "smartcare",
        "USER": "id-web",
        "PORT": "5432",
        "OPTIONS": {"sslmode": "require"},
        "CONN_MAX_AGE": 0,
    }


def test_database_settings_entra_missing_host():
    env = {k: v for k, v in ENTRA_ENV.items() if k != "PGHOST"}

    with pytest.raises(ImproperlyConfigured, match="PGHOST"):
        database_settings(env)


def test_storage_settings_default_is_none():
    assert storage_settings({}) is None


def test_storage_settings_azure(monkeypatch):
    sentinel = object()
    monkeypatch.setattr(cloud, "DefaultAzureCredential", lambda: sentinel)

    result = storage_settings({"MEDIA_STORAGE": "azure", "AZURE_STORAGE_ACCOUNT": "stsmartcare"})

    default = result["default"]
    assert default["BACKEND"] == "storages.backends.azure_storage.AzureStorage"
    assert default["OPTIONS"]["account_name"] == "stsmartcare"
    assert default["OPTIONS"]["azure_container"] == "media"
    assert default["OPTIONS"]["overwrite_files"] is False
    assert default["OPTIONS"]["token_credential"] is sentinel


def test_storage_settings_azure_signs_urls_for_photos(monkeypatch):
    # The container is private: hospital and doctor photos reach the app as URLs, so they must
    # carry a short-lived signature (user-delegation SAS from the identity), or Azure says 403.
    monkeypatch.setattr(cloud, "DefaultAzureCredential", object)

    result = storage_settings({"MEDIA_STORAGE": "azure", "AZURE_STORAGE_ACCOUNT": "stsmartcare"})

    assert result["default"]["OPTIONS"]["expiration_secs"] == 3600
