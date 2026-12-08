# v2.0-azure foundation (M8–M10) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make SmartCare deployable to Azure with one script and one pipeline: a production image (M8), Bicep for the core resources (M9) and an OIDC deploy pipeline with a migration job (M10). Everything is built and checked offline first. The first real deploy waits for Marwan's Azure account.

**Architecture:** The backend `Dockerfile` gains `dev` and `prod` targets. `prod` runs gunicorn with whitenoise, and `/healthz` answers before host checks. A new `config/cloud.py` turns environment variables into Django settings for the cloud: Entra (passwordless) Postgres, Blob media and HTTPS cookies. Settings only call it, so local `docker compose` is unchanged. `infra/main.bicep` is the 17 Nov skeleton split into modules, and it is deployed at resource-group scope by `infra/up.sh`. GitHub Actions deploys after CI passes on `main`, using OIDC. It skips itself until the repository variable `AZURE_ENABLED` is `true`, so nothing fails before the account exists.

**Tech Stack:** Django 5.2, gunicorn, whitenoise, django-storages[azure], azure-identity, Bicep (via Azure CLI 2.86 `az bicep`), GitHub Actions (`azure/login` OIDC), Azure Container Apps (Consumption), PostgreSQL Flexible Server B1ms, Key Vault, ACR Standard, Storage.

**Spec:** `docs/superpowers/specs/2026-11-24-smartcare-design.md` §8b, §9 and §10 milestones 8–10. ADRs 0003, 0004, 0006 and 0010.

**Scope of this plan:** milestones 8–10 plus the account checklist and the first deploy. Milestones 11 (Redis, Service Bus + Function, Azure Maps, pgvector) and 12 (App Insights/KQL, cost evidence, write-up, tag) get their own plan after the first deploy, when real costs and limits are known.

**Branches and PRs** (workflow: one stacked PR per feature; labels; assignee @me; milestones M8, M9 and M10 created on GitHub):
- PR A `feat/v2-prod-image`, Tasks 1–3, targets `main`. Labels `type: feature`, `area: backend`. Milestone M8.
- PR B `feat/v2-bicep`, Tasks 4–6, targets PR A. Labels `type: feature`, `area: infra`. Milestone M9.
- PR C `ci/v2-deploy`, Tasks 7–8, targets PR B. Labels `type: feature`, `area: infra`. Milestone M10.
- PR D `docs/v2-account`, Task 9, targets PR C. Label `type: docs`. Milestone M10.
- Task 10 (first deploy) runs only after Marwan confirms the account exists. Its write-up goes in its own PR.
- This plan is committed as the first commit of PR A.

## Global Constraints

- **No Azure account exists.** Tasks 1–9 must not call Azure: no `az login`, no deployment, no resource creation. Allowed offline: `az bicep build`, `az bicep lint`, docker builds and local containers.
- Region `uksouth`. One environment, `demo`. Resource group `rg-smartcare-demo`. Name prefix `smartcare-demo`, plus `uniqueString(resourceGroup().id)` where names must be globally unique.
- **No secrets and no personal data in the repo.** That covers the owner's email, UPN, object ID and subscription ID. `up.sh` reads them from `az` at run time; CI reads them from GitHub variables or secrets. The Django secret key lives only in Key Vault.
- Passwordless everywhere in Azure. Postgres uses Entra auth only (`passwordAuth: 'Disabled'`). ACR has `adminUserEnabled: false` and images are pulled by managed identity. Storage has `allowSharedKeyAccess: false` and `allowBlobPublicAccess: false`. GitHub reaches Azure through OIDC federated credentials, never a client secret.
- App logins stay Django sessions and JWT (ADR 0006). Entra is for infrastructure identity only.
- Cost guards are in Bicep: a resource-group budget of 10 (billing currency), and a Log Analytics daily cap of 0.3 GB. Container App `minReplicas: 0`.
- Local `docker compose up` behaves exactly as today: dev server, live reload, local Postgres, file-system media. The existing suite stays green; ruff check and format pass.
- Migrations run as a Container Apps job before the app switches image, never at container start-up in Azure.
- Commits: Conventional Commits ending with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. PR bodies end with the Claude Code line.

## Review Focus

1. **Health probes reach the app by its internal IP**, not its public host. `/healthz` with `Host: 10.0.0.7:8000` and `ALLOWED_HOSTS=["smartcare.example"]` must return 200, not 400. (Task 2)
2. **Probes use plain HTTP inside the environment.** `SECURE_SSL_REDIRECT` stays off; ingress `allowInsecure: false` does the redirect. `check --deploy` silences only `security.W008`, with the reason in a comment. (Task 2)
3. **Running `up.sh` again**, or after `down.sh`, must work. A soft-deleted Key Vault with the same name blocks re-creation, so `down.sh` purges it. A second `up.sh` keeps the existing Django secret instead of rotating it, which would log everyone out. (Task 6)
4. **Before the account exists**, `deploy.yml` and `infra.yml` show as skipped, not failed, and they are not required checks. Fork PRs never get Azure credentials. (Tasks 7–8)
5. **Scale from zero:** the first request after idle can take a minute or more. The smoke test retries `/healthz` for up to 180 s and passes only when `version` equals the deployed commit, so an old revision answering doesn't count as success. (Task 7)

---

## File Structure

| File | Responsibility |
|---|---|
| `backend/Dockerfile` | `base`, `dev` (today's image) and `prod` (gunicorn, collectstatic, no dev deps) targets |
| `backend/config/cloud.py` | Pure functions: env → `DATABASES`, `STORAGES`, security settings |
| `backend/config/settings.py` | Calls `cloud.py`; whitenoise; `APP_VERSION`; middleware order |
| `backend/core/health.py` | `HealthCheckMiddleware`: `/healthz` before host validation |
| `backend/core/db/entra/base.py` | Postgres backend with managed-identity token (from the skeleton) |
| `scripts/smoke-image.sh` | Builds and runs the prod image against Postgres and checks it (CI and local) |
| `docker-compose.yml` | `target: dev` |
| `infra/main.bicep`, `infra/main.bicepparam`, `infra/bicepconfig.json` | Entry point, non-personal parameters, lint rules |
| `infra/modules/*.bicep` | `monitoring`, `identity`, `registry`, `keyvault`, `postgres`, `storage`, `apps`, `budget`, `ci-access` |
| `infra/tests/test_template.py` | Invariants checked on the compiled ARM JSON |
| `infra/up.sh`, `infra/down.sh`, `infra/scripts/run-job.sh` | Create/deploy, delete/purge, run a job and wait |
| `.github/workflows/ci.yml` | New `infra` job (offline); `docker` job runs the smoke test |
| `.github/workflows/deploy.yml`, `.github/workflows/infra.yml` | Gated Azure deploy and what-if |
| `docs/migration/00-azure-account.md`, `docs/migration/README.md` | Owner checklist; dated migration log |
| `docs/adr/0011-passwordless-postgres-admins.md` | Why the app identity is an Entra admin of the server |

---

### Task 1: Production image

**Files:**
- Modify: `backend/Dockerfile`, `docker-compose.yml`, `backend/pyproject.toml` (+ `uv.lock`), `.github/workflows/ci.yml` (`docker` job)
- Create: `scripts/smoke-image.sh`

**Interfaces:**
- Produces: image target `prod`. It listens on 8000, takes build arg `APP_VERSION` (default `dev`) and exposes it as env `APP_VERSION`. It is user 10001 and its CMD is `gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 2 --threads 4 --timeout 60 --access-logfile -`. Static files are collected at build time with `DJANGO_COLLECTSTATIC=1`, a dummy `SECRET_KEY` and `DEBUG=false`.
- Produces: `scripts/smoke-image.sh [image-tag]`. It exits 0 only if every check below passes. It always removes its containers and network.

- [ ] **Step 1: Write the smoke script (the test).** It builds `--target prod --build-arg APP_VERSION=smoke-123`, then starts `postgres:16-alpine` and the image on a private docker network. The app gets `DEBUG=false`, `SECRET_KEY` (random), `DATABASE_URL`, `ALLOWED_HOSTS=localhost` and `STATIC_STORAGE=manifest`. The script runs `python manage.py migrate --noinput` in the container, then checks:
  - `curl localhost:<port>/healthz` → 200, body `{"status": "ok", "version": "smoke-123"}`;
  - `GET /` → 200;
  - the first `/static/…css` path found in `/`'s HTML → 200 (whitenoise);
  - `docker exec … python manage.py check --deploy --fail-level WARNING` → exit 0;
  - `docker exec … id -u` → `10001`.
- [ ] **Step 2: Run it.** `bash scripts/smoke-image.sh`. Expected: FAIL, because there is no `prod` target.
- [ ] **Step 3: Implement.**
  - Add the runtime dependencies `gunicorn`, `whitenoise`, `django-storages[azure]` and `azure-identity`, pinned to exact versions like the rest.
  - Split the Dockerfile into `base` (uv, deps without dev, `--no-install-project`), `dev` (today's steps unchanged: dev deps, `APP_UID`/`APP_GID`, runserver) and `prod` (copy source, collectstatic, `useradd --uid 10001`, gunicorn CMD).
  - Set `target: dev` in compose.
  - Add whitenoise middleware right after `SecurityMiddleware`. `STATIC_STORAGE=manifest` selects `whitenoise.storage.CompressedManifestStaticFilesStorage`; otherwise keep today's storage, so tests and dev need no collectstatic.
  - `/healthz` and `check --deploy` come from Task 2; until then the script fails at those checks only.
- [ ] **Step 4: Run.** `docker compose build web && docker compose run --rm web pytest -q -p no:cacheprovider` → all pass (dev image unchanged). `bash scripts/smoke-image.sh` now fails only on `/healthz` and `check --deploy`.
- [ ] **Step 5: CI.** In the `docker` job, replace the plain build with `bash scripts/smoke-image.sh`. Commit: `build(backend): add a production image target with gunicorn and whitenoise`.

### Task 2: Health check and cloud settings

**Files:**
- Create: `backend/core/health.py`, `backend/config/cloud.py`, `backend/core/tests/test_health.py`, `backend/config/tests/test_cloud.py` (add `__init__.py`)
- Modify: `backend/config/settings.py`

**Interfaces:**
- Produces: `core.health.HealthCheckMiddleware`, first in `MIDDLEWARE`. For `GET` or `HEAD` on exactly `/healthz` it returns `JsonResponse({"status": "ok", "version": settings.APP_VERSION})` without touching the database or `request.get_host()`. Every other request passes through.
- Produces: `config.cloud.security_settings(env: Mapping[str, str]) -> dict[str, object]`. With `HTTPS=true` it returns:
  - `SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")`;
  - `SESSION_COOKIE_SECURE = True` and `CSRF_COOKIE_SECURE = True`;
  - `SECURE_HSTS_SECONDS = 3600`;
  - `CSRF_TRUSTED_ORIGINS = ["https://" + h for h in ALLOWED_HOSTS]`;
  - `SILENCED_SYSTEM_CHECKS = ["security.W008"]`.
  Otherwise it returns `{}`.
- `settings.py`: `APP_VERSION = env("APP_VERSION", default="dev")`, then `globals().update(cloud.security_settings(os.environ))`. Task 3 adds the database and storage helpers the same way.

- [ ] **Step 1: Failing tests.**
  - `test_healthz_ok_without_db_or_host_check`: with `override_settings(ALLOWED_HOSTS=["smartcare.example"], APP_VERSION="abc")`, `Client().get("/healthz", HTTP_HOST="10.0.0.7:8000")` → 200, JSON `{"status": "ok", "version": "abc"}`. Use `django_assert_num_queries(0)`.
  - `test_other_paths_still_check_host`: `/` with that host → 400.
  - `test_healthz_rejects_post`: POST → not handled by the middleware (status ≠ 200 JSON ok).
  - `test_security_settings_off_by_default`: `security_settings({}) == {}`.
  - `test_security_settings_https`: `security_settings({"HTTPS": "true", "ALLOWED_HOSTS": "a.example,b.example"})` has `CSRF_TRUSTED_ORIGINS == ["https://a.example", "https://b.example"]`, secure cookies, the proxy header, and silences exactly `["security.W008"]`.
- [ ] **Step 2: Run them.** `docker compose run --rm web pytest core/tests/test_health.py config/tests -q -p no:cacheprovider`. Expected: FAIL (modules missing).
- [ ] **Step 3: Implement** both modules and the settings wiring. Put a comment above the W008 silence: "Container Apps ingress redirects to HTTPS; probes inside the environment use plain HTTP."
- [ ] **Step 4: Run** those tests plus the full suite and `bash scripts/smoke-image.sh`. The smoke run passes the env `HTTPS=true`. Expected: all pass, including `check --deploy`.
- [ ] **Step 5: Commit.** `feat(backend): add /healthz and HTTPS settings for the cloud`.

### Task 3: Passwordless database and Blob media (configuration only)

**Files:**
- Create: `backend/core/db/__init__.py`, `backend/core/db/entra/__init__.py`, `backend/core/db/entra/base.py`, `backend/core/tests/test_entra_db.py`
- Modify: `backend/config/cloud.py`, `backend/config/tests/test_cloud.py`, `backend/config/settings.py`, `.env.example`

**Interfaces:**
- Produces: `config.cloud.database_settings(env) -> dict | None`.
  - With `DB_AUTH=entra`, it returns `{"ENGINE": "core.db.entra", "HOST": env["PGHOST"], "NAME": env["PGDATABASE"], "USER": env["PGUSER"], "PORT": "5432", "OPTIONS": {"sslmode": "require"}, "CONN_MAX_AGE": 0}`.
  - Otherwise it returns `None`, and settings keep `DATABASE_URL`.
  - A missing `PGHOST`, `PGDATABASE` or `PGUSER` raises `ImproperlyConfigured`, naming the variable.
- Produces: `config.cloud.storage_settings(env) -> dict | None`.
  - With `MEDIA_STORAGE=azure`, it returns a `default` storage of `storages.backends.azure_storage.AzureStorage` with options `account_name=env["AZURE_STORAGE_ACCOUNT"]`, `azure_container="media"`, `overwrite_files=False` and `token_credential=DefaultAzureCredential()`.
  - Otherwise it returns `None`.
- Produces: `core.db.entra.base.DatabaseWrapper`. It is the skeleton's class, but the credential is created lazily on first connect through `_credential()` with `functools.cache`, so importing it needs no Azure environment.

- [ ] **Step 1: Failing tests.**
  - `test_database_settings_default_is_none`.
  - `test_database_settings_entra`: exact dict.
  - `test_database_settings_entra_missing_host`: raises `ImproperlyConfigured`, and the message contains `PGHOST`.
  - `test_storage_settings_azure`: monkeypatch `DefaultAzureCredential` with a sentinel; check the backend, account and container, `overwrite_files is False`, and that the credential is the sentinel.
  - `test_entra_wrapper_uses_token_as_password`: monkeypatch `_credential` to return a fake whose `get_token(scope)` records the scope and returns `.token == "tok"`. `get_connection_params()` then has `password == "tok"` and `sslmode == "require"`, and the recorded scope is `https://ossrdbms-aad.database.windows.net/.default`. Build the wrapper from a settings dict; never connect.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.**
  - Settings apply both helpers when they return non-`None`.
  - The licence download view keeps working unchanged, because it reads files through `storage.open`.
  - Document `DB_AUTH`, `MEDIA_STORAGE`, `HTTPS` and `APP_VERSION` in `.env.example`, each commented as "Azure only".
- [ ] **Step 4: Run** the full suite, ruff and the smoke script → pass.
- [ ] **Step 5: Commit** `feat(backend): passwordless Postgres and Blob media for Azure (off by default)`. Then open PR A, with the plan commit first.

### Task 4: Bicep modules (core resources)

**Files:**
- Create: `infra/main.bicep`, `infra/main.bicepparam`, `infra/bicepconfig.json`, `infra/modules/{monitoring,identity,registry,keyvault,postgres,storage,apps,budget,ci-access}.bicep`

**Interfaces:**
- `main.bicep` params (none hold personal data in the repo):
  - `location` (default `resourceGroup().location`);
  - `ownerObjectId`, `ownerPrincipalName` (Postgres Entra admin + Key Vault Secrets Officer);
  - `budgetEmail`;
  - `githubPrincipalId` (default `''`, which skips `ci-access`);
  - `deployApps` (bool, default `true`);
  - `webImage` (default `''`; required when `deployApps`);
  - `allowedHosts` (default `''`; the app's FQDN is appended).
- `main.bicepparam` sets only `location = 'uksouth'`.
- Outputs: `webUrl` (`''` when no apps), `acrName`, `acrLoginServer`, `keyVaultName`, `webAppName`, `migrateJobName`, `seedJobName`, `pgHost`. No output carries a key or secret.
- Modules, starting from the skeleton:
  - **monitoring:** Log Analytics with 30-day retention and `dailyQuotaGb: json('0.3')`. App Insights is left for M12.
  - **identity:** user-assigned identity `id-smartcare-demo-web`.
  - **registry:** ACR **Standard**, admin user off. The free account covers one Standard registry for 12 months; Basic would be billed daily. Grants `AcrPull` to the web identity and `AcrPush` to `githubPrincipalId` when it is set.
  - **keyvault:** RBAC mode, soft-delete 7 days, purge protection off. It creates **no** secret. Grants `Key Vault Secrets User` to the web identity, and `Key Vault Secrets Officer` to the owner and to the GitHub principal when set.
  - **postgres:**
    - B1ms Burstable, version 16, 32 GB, Entra only, no HA, 7-day backups.
    - Database `smartcare`.
    - Firewall rule `AllowAzureServices` 0.0.0.0, with a comment that private networking is out of scope.
    - Two Entra admins: the owner (`User`), and the web identity (`ServicePrincipal`, named after the identity). Record the reason in ADR 0011.
  - **storage:**
    - StorageV2 Standard_LRS, `allowSharedKeyAccess: false`, `allowBlobPublicAccess: false`, `minimumTlsVersion: 'TLS1_2'`.
    - Private container `media`.
    - `Storage Blob Data Contributor` for the web identity.
  - **apps** (only when `deployApps`):
    - Environment `cae-smartcare-demo`.
    - Container app `ca-smartcare-web`: external ingress on port 8000, `allowInsecure: false`. Liveness and readiness probes on `GET /healthz`. CPU 0.5, memory `1Gi`, replicas 0–2. The Django secret is a Key Vault reference to `django-secret-key` through the web identity.
    - Env: `DEBUG=false`, `HTTPS=true`, `ALLOWED_HOSTS` (the app's own FQDN, built from the environment's `defaultDomain`, plus `allowedHosts`), `DB_AUTH=entra`, `PGHOST`, `PGDATABASE=smartcare`, `PGUSER=<identity name>`, `AZURE_CLIENT_ID`, `MEDIA_STORAGE=azure`, `AZURE_STORAGE_ACCOUNT` and `STATIC_STORAGE=manifest`. `TIME_ZONE` keeps the app's default, so the demo behaves as it does locally.
    - Two manual-trigger jobs with the same image, identity, secret and env: `caj-smartcare-migrate` (`python manage.py migrate --noinput`) and `caj-smartcare-seed` (`python manage.py seed_demo`). Each has replica timeout 600 s and retry limit 0.
  - **budget:** `Microsoft.Consumption/budgets` at resource-group scope. Amount 10, monthly. Notifications at 80% actual and 100% forecast to `budgetEmail`. Start date is the first day of the current month, from `utcNow('yyyy-MM-01')` as a param default.
  - **ci-access:** grants the GitHub principal `Contributor` and `Role Based Access Control Administrator` on the resource group.
- `bicepconfig.json` makes these analyzer rules `error`: `secure-parameter-default`, `outputs-should-not-contain-secrets`, `no-hardcoded-env-urls`, `no-unused-params`, `use-secure-value-for-secure-inputs`. `use-recent-api-versions` is a `warning`.

- [ ] **Step 1:** Write the modules and `main.bicep`. Each role assignment's `name` is `guid(scope.id, principalId, roleId)`, so re-deploying is idempotent.
- [ ] **Step 2: Run** `az bicep lint --file infra/main.bicep` and `az bicep build --file infra/main.bicep --stdout > /dev/null`. Expected: no errors. (First use downloads Bicep into `~/.azure/bin`; no login needed.)
- [ ] **Step 3: Commit** `feat(infra): Bicep modules for the core Azure resources`.

### Task 5: Template invariants test and CI `infra` job

**Files:**
- Create: `infra/tests/test_template.py`, `infra/tests/conftest.py`
- Modify: `.github/workflows/ci.yml`

**Interfaces:**
- `conftest.py` provides the fixture `template`: the compiled JSON from `az bicep build --file infra/main.bicep --stdout`, built once per session. Module resources are nested under `Microsoft.Resources/deployments`, so add a helper `resources(template, type) -> list[dict]` that walks them. The tests run with `uv run --no-project --with pytest==<pin> pytest infra/tests`.

- [ ] **Step 1: Write the tests.** Compare literal values. Where Bicep compiles a value to an expression string, such as `"[json('0.3')]"`, compare that exact string.
  - `test_registry_has_no_admin_user`
  - `test_postgres_is_entra_only_b1ms_v16`
  - `test_storage_denies_shared_keys_and_public_blobs`
  - `test_web_app_scales_to_zero_and_probes_healthz`: `minReplicas == 0`, two probes on `/healthz`, `allowInsecure` false.
  - `test_migrations_run_as_a_job_not_at_startup`: the app's container has no `command`, and the migrate job's args contain `migrate`.
  - `test_log_analytics_daily_cap`
  - `test_budget_is_10`
  - `test_no_secure_param_has_a_default`
  - `test_keyvault_creates_no_secret`: no `Microsoft.KeyVault/vaults/secrets` resource.
  - `test_param_file_holds_no_personal_data`: `main.bicepparam` mentions no param other than `location`.
- [ ] **Step 2: Run** them against a deliberately broken template to see one fail (for example, temporarily set `minReplicas: 1`), then restore it and run again. Expected: FAIL, then PASS.
- [ ] **Step 3: CI.** Add a job `infra` on `ubuntu-latest` that runs `az bicep install`, lint, build, and the tests above. Azure CLI is preinstalled on the runner; no login. Add `infra` to the required checks on `main` only after PR B is merged (`gh api` branch-protection update; ask Marwan first).
- [ ] **Step 4: Commit** `test(infra): check template invariants in CI`.

### Task 6: `up.sh`, `down.sh`, ADR 0011

**Files:**
- Create: `infra/up.sh`, `infra/down.sh`, `infra/scripts/run-job.sh`, `docs/adr/0011-passwordless-postgres-admins.md`
- Modify: `docs/adr/README.md` (index)

**Interfaces:**
- `infra/up.sh` (bash, `set -euo pipefail`). It refuses to run without `az account show` succeeding.
  1. `az group create -n rg-smartcare-demo -l uksouth`.
  2. Read the owner: `ownerObjectId`/`ownerPrincipalName` from `az ad signed-in-user show`, and `budgetEmail` from `$BUDGET_EMAIL` or the UPN. Read `githubPrincipalId` from `az ad sp list --display-name smartcare-github --query [0].id`, empty if none.
  3. Deploy with `deployApps=false`.
  4. If `django-secret-key` is missing from the vault, set it to `python3 -c 'import secrets; print(secrets.token_urlsafe(50))'`. Never print it.
  5. Unless `$WEB_IMAGE` is given, build `--target prod --platform linux/amd64 --build-arg APP_VERSION=$(git rev-parse --short HEAD)`, `az acr login`, and push `<acr>/smartcare-web:<sha>`.
  6. Deploy with `deployApps=true webImage=…`.
  7. Run the migrate job with `run-job.sh`.
  8. Print `webUrl` and say "Seed demo data: infra/scripts/run-job.sh seed".
- `infra/scripts/run-job.sh <migrate|seed> [image]`: if an image is given, update the job's image; start the job; poll `az containerapp job execution show` every 10 s for up to 600 s. Exit 0 on `Succeeded`. Otherwise print the last 50 log lines and exit 1.
- `infra/down.sh`: ask for confirmation unless `--yes`. It records the Key Vault name first, then runs `az group delete --yes`, then `az keyvault purge` on that vault. It prints "Deleted; nothing in rg-smartcare-demo is billing now."
- ADR 0011 explains the decision. The web identity is an Entra admin of the Postgres server because migrations need DDL and the demo has one app. The owner is the second admin. The alternative was a least-privilege role created by SQL (`pgaadauth_create_principal`), left as hardening.

- [ ] **Step 1:** Write the scripts. Check them with `docker run --rm -v "$PWD":/mnt koalaman/shellcheck:stable infra/*.sh infra/scripts/*.sh scripts/*.sh`; expect no findings.
- [ ] **Step 2: Dry check without an account.** `bash infra/up.sh` with no Azure login prints "Log in first: az login" and exits 1, having created nothing.
- [ ] **Step 3: Commit** `feat(infra): up/down scripts and job runner`, and the ADR as `docs(adr): passwordless Postgres admins`. Open PR B.

### Task 7: Deploy pipeline (gated)

**Files:**
- Create: `.github/workflows/deploy.yml`, `scripts/smoke-url.sh`

**Interfaces:**
- **Trigger:** `workflow_run` of `CI` (completed, branch `main`), plus `workflow_dispatch`.
- **Job condition:** `vars.AZURE_ENABLED == 'true' && (github.event_name == 'workflow_dispatch' || github.event.workflow_run.conclusion == 'success')`.
- **Environment:** `demo`. **Permissions:** `id-token: write`, `contents: read`. **Concurrency:** `deploy-demo`, not cancelled.
- **Steps:**
  1. Check out the `workflow_run` head SHA.
  2. `azure/login` with `client-id: vars.AZURE_CLIENT_ID`, `tenant-id: vars.AZURE_TENANT_ID` and `subscription-id: vars.AZURE_SUBSCRIPTION_ID`.
  3. Read the outputs of deployment `main` in `vars.AZURE_RESOURCE_GROUP`.
  4. Build `--target prod --build-arg APP_VERSION=<short sha>` and push `<acr>/smartcare-web:<short sha>`.
  5. `infra/scripts/run-job.sh migrate <image>`.
  6. Update the seed job's image.
  7. `az containerapp update --image <image>`.
  8. `scripts/smoke-url.sh <webUrl> <short sha>`.
- `scripts/smoke-url.sh <url> <version>` polls `<url>/healthz` every 10 s for up to 180 s. It exits 0 when the JSON `version` equals `<version>`; otherwise it prints the last response and exits 1. It then checks `GET <url>/` → 200.

- [ ] **Step 1: Test `smoke-url.sh` locally** against the Task 1 smoke container. Expected: it passes with version `smoke-123` and fails within the timeout with `wrong`. (Set the timeout with `SMOKE_TIMEOUT=20` for this test.)
- [ ] **Step 2:** Write `deploy.yml`. Validate it with `docker run --rm -v "$PWD":/repo -w /repo rhysd/actionlint:latest`; expect no findings.
- [ ] **Step 3: Verify the gate after merge.** GitHub runs `workflow_run` workflows only from the default branch, so this can't be seen on the PR. After PR C reaches `main`, the next CI run on `main` must trigger `deploy.yml` with the deploy job **skipped** (`AZURE_ENABLED` unset), and `main` stays green.
- [ ] **Step 4: Commit** `ci: deploy to Azure Container Apps after CI (off until AZURE_ENABLED)`.

### Task 8: Infra what-if on PRs and manual infra deploy

**Files:**
- Create: `.github/workflows/infra.yml`

**Interfaces:**
- **`what-if` job:**
  - Runs on `pull_request` with paths `infra/**`.
  - Runs only if `vars.AZURE_ENABLED == 'true'` and `github.event.pull_request.head.repo.full_name == github.repository` (no fork credentials).
  - Permissions: `id-token: write`, `contents: read`, `pull-requests: write`.
  - It runs `az deployment group what-if --result-format ResourceIdOnly` with the same params `up.sh` uses. The owner values come from `vars.AZURE_OWNER_OBJECT_ID` and the secrets `AZURE_OWNER_UPN` and `BUDGET_EMAIL`, and `webImage` is the current image of `ca-smartcare-web`.
  - It posts or updates one PR comment headed `### Bicep what-if`, trimmed to 60 000 characters.
- **`deploy-infra` job:** `workflow_dispatch` only, environment `demo`. It runs `infra/up.sh` with `WEB_IMAGE` set to the current image, so it doesn't rebuild.

- [ ] **Step 1:** Write `infra.yml`. Run actionlint as in Task 7 → no findings.
- [ ] **Step 2:** On PR C, confirm the what-if job shows skipped, not failed.
- [ ] **Step 3: Commit** `ci: Bicep what-if on infra PRs and manual infra deploy`. Open PR C.

### Task 9: Owner checklist and migration log

**Files:**
- Create: `docs/migration/00-azure-account.md`, `docs/migration/README.md`
- Modify: `README.md` (a short "v2 in progress" line under the story), `CHANGELOG.md` (Unreleased)

**Content of `00-azure-account.md`.** Marwan follows it; each step has the command and what "done" looks like.
1. **Sign up** for the Azure free account: phone plus a non-prepaid card. The $200 credit lasts 30 days; plan the deploy days inside that window.
2. **Turn on MFA** for the account.
3. **Budget:** set a £10 subscription budget with an email alert in the portal (Cost Management → Budgets). This comes first, before any resource.
4. **Tools:** `az login`; `az bicep install`; `az account show` shows the subscription.
5. **Register resource providers** (one command): `Microsoft.App`, `Microsoft.ContainerRegistry`, `Microsoft.DBforPostgreSQL`, `Microsoft.KeyVault`, `Microsoft.OperationalInsights`, `Microsoft.Storage`, `Microsoft.ManagedIdentity`, `Microsoft.Consumption`.
6. **GitHub OIDC:**
   - `az ad app create --display-name smartcare-github`, then `az ad sp create`.
   - Two federated credentials, subjects `repo:kill-aadi/smartcare:environment:demo` and `repo:kill-aadi/smartcare:pull_request`.
   - The app gets no secret.
7. **GitHub settings:**
   - Environment `demo`.
   - Variables `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `AZURE_RESOURCE_GROUP=rg-smartcare-demo`, `AZURE_OWNER_OBJECT_ID`.
   - Secrets `AZURE_OWNER_UPN`, `BUDGET_EMAIL`.
   - Leave `AZURE_ENABLED` unset until step 8 succeeds.
8. **First deploy:** `bash infra/up.sh`, then `infra/scripts/run-job.sh seed`, then open the printed URL. Then set `AZURE_ENABLED=true`.
9. **Teardown** after capturing evidence: `bash infra/down.sh`.

`docs/migration/README.md` is the dated log (spec §9 "Migration narrative"). It starts with one entry for this plan's offline work: what was built and how it was checked. It also has empty headings for the steps still to come.

- [ ] **Step 1:** Write the docs. Every command in the checklist must match the scripts and workflows byte for byte. Check this with `grep` for each variable name across `infra/` and `.github/`.
- [ ] **Step 2: Commit** `docs: Azure account checklist and migration log`. Open PR D. Merging needs Marwan's go-ahead.

### Task 10: First deploy (only after Marwan says the account exists)

- [ ] **Step 1:** Marwan works through checklist steps 1–7. Claude guides; Claude never sees the card details or passwords.
- [ ] **Step 2:** Run `bash infra/up.sh`. Expected: it prints `webUrl`, and the migrate job reports `Succeeded`.
- [ ] **Step 3:** Run `infra/scripts/run-job.sh seed` and `scripts/smoke-url.sh <webUrl> <sha>` → pass. Log in on the web as `admin@smartcare.test`. Upload a hospital licence, then open it as the admin (this checks Blob read and write through the identity).
- [ ] **Step 4:** Set `AZURE_ENABLED=true`. Merge a no-op docs change, and see `deploy.yml` deploy and smoke-test the new SHA.
- [ ] **Step 5:** Write the log entry in `docs/migration/README.md`: what broke and how it was fixed, plus screenshots of the portal resources and the pipeline run, and the cost so far from Cost Management. Then `bash infra/down.sh` unless Marwan wants it up. Open the write-up PR.
- [ ] **Step 6:** Write the M11–M12 plan, using the measured costs.
