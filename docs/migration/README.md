# Migration log: v1.0-fyp → v2.0-azure

A dated record of moving SmartCare to Azure, written as it happens: what was done, how it was checked, what broke
and how it was fixed. Design: [§9 of the spec](../superpowers/specs/2026-11-24-smartcare-design.md). Before the
first deploy, the owner works through [the account checklist](00-azure-account.md), then builds the demo by hand
with [the Portal walkthrough](01-portal-walkthrough.md) before rebuilding it with Bicep.

## 2026-12-08: built and checked offline (M8–M10)
No Azure account yet, so everything was built to run unchanged once one exists, and checked without one.

- **Production image (M8):** the Dockerfile's `prod` target runs gunicorn, serves static files with whitenoise and
  answers `/healthz` with the commit it was built from. `scripts/smoke-image.sh` runs it against Postgres in CI and
  checks `/healthz`, a page, a static file, `check --deploy` and the non-root user.
  - *What broke:* the vendored Bootstrap and Chart.js files point to source maps that aren't vendored, so hashing
    static files failed. Fixed with a storage class that leaves source-map comments alone.
  - *What broke:* Container Apps probes call each replica by its internal IP, which Django rejects as a host.
    `/healthz` now answers before the host check.
- **Cloud settings:** environment variables switch on passwordless Postgres (managed identity), private Blob
  storage for uploads and HTTPS settings. Unset, local `docker compose up` is unchanged.
- **Bicep (M9):** `infra/main.bicep` and its modules describe the whole demo in one resource group: registry,
  Key Vault, Postgres, storage, Container Apps, logs, a budget and the GitHub deploy identity's roles.
  `infra/tests/` checks the compiled template: no passwords, nothing public, scale to zero, capped cost.
  Decision: [ADR 0011](../adr/0011-passwordless-postgres-admins.md).
- **Pipeline (M10):** after CI passes on `main`, `deploy.yml` builds, migrates, deploys and smoke-tests. It stays
  off until `AZURE_ENABLED` is set. Infra PRs get a Bicep what-if comment.

## Still to come
- First deploy: what broke, and screenshots of the resources and the pipeline run
- Measured cost of a running day, from Cost Management
- M11: Redis, Service Bus + Azure Function notifications, Azure Maps travel times, pgvector
- M12: Application Insights and KQL queries, the architecture before and after, "reproduce in ~30 minutes",
  teardown, tag `v2.0-azure`
