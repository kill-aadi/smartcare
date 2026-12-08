"""Postgres backend that signs in with the container's managed identity: no password exists.

Azure Database for PostgreSQL accepts an Entra access token as the password. azure-identity caches
the ~1 h token and refreshes it, so each new connection asks for a token and gets a valid one.
"""

from functools import cache

from django.db.backends.postgresql import base

_SCOPE = "https://ossrdbms-aad.database.windows.net/.default"


@cache
def _credential():
    # Created on first connect, not at import, so importing this module needs no Azure environment.
    # In Azure it uses the managed identity named by AZURE_CLIENT_ID; locally, your `az login`.
    from azure.identity import DefaultAzureCredential

    return DefaultAzureCredential()


class DatabaseWrapper(base.DatabaseWrapper):
    def get_connection_params(self):
        params = super().get_connection_params()
        params["password"] = _credential().get_token(_SCOPE).token
        params["sslmode"] = "require"
        return params
