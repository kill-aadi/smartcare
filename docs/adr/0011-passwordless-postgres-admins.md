# 0011. The web app's managed identity is a Postgres Entra admin (v2)

- **Status:** Accepted
- **Date:** 2026-12-08

## Context
In Azure, PostgreSQL accepts Entra sign-ins only: no database password exists (design §9). The web app and its
migration job sign in with a user-assigned managed identity. That identity needs a database role. Migrations
create and alter tables, so the role needs DDL rights on the `smartcare` database.

Postgres only learns about an Entra identity when an Entra admin creates a role for it (`pgaadauth_create_principal`)
or when the identity is itself made an Entra admin of the server.

## Decision
`infra/modules/postgres.bicep` makes two Entra admins: the owner (a user, for manual access) and the web app's
managed identity (a service principal). The app connects as the identity, with no extra SQL step.

## Consequences
- Deploying is one Bicep run, with no SQL script that has to run as the owner between steps.
- The app's identity has admin rights on the server: more than a running web app needs. A bug or a compromised
  container could change any database on the server. The demo server holds one database of synthetic data.
- The server accepts one admin change at a time, so the second admin `dependsOn` the first.

## Alternatives considered
- **A least-privilege role created by SQL:** the owner runs `pgaadauth_create_principal` and grants only what the
  app needs, with a separate role for migrations. Better for production, but it adds a manual or scripted SQL step
  to every fresh deploy. Left as hardening for later.
- **Password authentication with the password in Key Vault:** simpler to set up, but it puts a long-lived secret
  back into the system that v2 is meant to remove.
