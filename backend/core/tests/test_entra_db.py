from types import SimpleNamespace

from django.db import connection

from core.db.entra import base

SCOPE = "https://ossrdbms-aad.database.windows.net/.default"


def test_entra_wrapper_uses_token_as_password(monkeypatch):
    scopes = []

    class FakeCredential:
        def get_token(self, scope):
            scopes.append(scope)
            return SimpleNamespace(token="tok")

    monkeypatch.setattr(base, "_credential", lambda: FakeCredential())
    settings_dict = {
        **connection.settings_dict,
        "ENGINE": "core.db.entra",
        "HOST": "db.example",
        "NAME": "smartcare",
        "USER": "id-web",
        "PASSWORD": "",
        "OPTIONS": {"sslmode": "require"},
    }

    params = base.DatabaseWrapper(
        settings_dict
    ).get_connection_params()  # builds params, no connect

    assert params["password"] == "tok"
    assert params["sslmode"] == "require"
    assert scopes == [SCOPE]
