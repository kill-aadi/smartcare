from config.cloud import security_settings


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
