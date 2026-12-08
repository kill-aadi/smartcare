# Architecture Decision Records

Short, one-page records of decisions that shape SmartCare. New decisions copy [0000-template.md](0000-template.md).

| # | Decision | Status |
|---|---|---|
| [0001](0001-postgresql-over-mysql.md) | PostgreSQL instead of MySQL | Accepted |
| [0002](0002-django-templates-htmx-over-spa.md) | Server-rendered dashboards (Django templates + HTMX) | Accepted |
| [0003](0003-container-apps-over-app-service-aks.md) | Azure Container Apps for hosting (v2) | Accepted |
| [0004](0004-bicep-over-terraform.md) | Bicep for infrastructure as code (v2) | Accepted |
| [0005](0005-ai-assisted-development.md) | AI-assisted development, reviewed per milestone | Accepted |
| [0006](0006-no-entra-external-id-login.md) | Keep app logins in Django (no Entra External ID) | Accepted |
| [0007](0007-jwt-for-mobile-session-for-web.md) | JWT for the patient app, sessions for the web dashboards | Accepted |
| [0008](0008-simulated-payments.md) | Simulated payments in v1 | Accepted |
| [0009](0009-classifier-over-bert-claim.md) | A small TF-IDF classifier instead of the report's BERT claim | Accepted |
| [0010](0010-maps-deep-links-now-azure-maps-later.md) | Map deep links and straight-line estimates now, Azure Maps later | Accepted |
| [0011](0011-passwordless-postgres-admins.md) | The web app's managed identity is a Postgres Entra admin (v2) | Accepted |
