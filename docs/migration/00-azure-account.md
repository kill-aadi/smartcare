# Before the first deploy: Azure account checklist

Do these once, in order. Each step says what "done" looks like. Nothing in the repo needs your card, password,
email or IDs: the scripts ask `az` who you are, and GitHub keeps the rest in its variables and secrets.

## 1. Create the Azure free account
Sign up at <https://azure.microsoft.com/free>. You need a phone and a debit or credit card that isn't prepaid.

- The **$200 credit lasts 30 days** from sign-up. Plan the deploy days inside that window.
- The account has a **spending limit**: you aren't charged unless you choose to upgrade to pay-as-you-go.
- The **12-month free services** (PostgreSQL B1ms 750 h a month, one Standard container registry) continue
  only after an upgrade to pay-as-you-go.

**Done:** you can sign in to <https://portal.azure.com>.

## 2. Turn on multi-factor authentication
In <https://mysignins.microsoft.com/security-info>, add the Microsoft Authenticator app.

**Done:** signing in asks for a second step.

## 3. Set a budget alert first
Portal → **Cost Management** → **Budgets** → **Add**. Scope: your subscription. Amount: **£10** a month.
Alerts: 80% actual and 100% forecast, to your email. (`infra/main.bicep` also adds a budget of 10 on the
SmartCare resource group. This one also covers anything created by hand.)

**Done:** the budget is listed under Budgets.

## 4. Sign in from the terminal
The Azure CLI is already installed on this Mac (`az version`).

```bash
az login
az bicep install
az account show --query "{name:name, id:id, tenantId:tenantId}" -o table
```

**Done:** `az account show` prints your subscription.

## 5. Register the resource providers
New subscriptions must opt in to each Azure service once:

```bash
for p in Microsoft.App Microsoft.ContainerRegistry Microsoft.DBforPostgreSQL Microsoft.KeyVault \
         Microsoft.OperationalInsights Microsoft.Storage Microsoft.ManagedIdentity Microsoft.Consumption; do
  az provider register --namespace "$p"
done
```

**Done:** `az provider show -n Microsoft.App --query registrationState -o tsv` prints `Registered` (it can take a
few minutes).

## 6. Let GitHub Actions sign in (OIDC, no secret)
This creates an identity, `smartcare-github`, that GitHub can use *only* from this repository's `demo` environment
and its pull requests. It has no password or client secret. `infra/up.sh` finds it by name and grants it roles on
the SmartCare resource group only.

```bash
APP_ID="$(az ad app create --display-name smartcare-github --query appId -o tsv)"
SP_ID="$(az ad sp create --id "$APP_ID" --query id -o tsv)"
for subject in environment:demo pull_request; do
  az ad app federated-credential create --id "$APP_ID" --parameters "{
    \"name\": \"github-${subject%%:*}\",
    \"issuer\": \"https://token.actions.githubusercontent.com\",
    \"subject\": \"repo:kill-aadi/smartcare:$subject\",
    \"audiences\": [\"api://AzureADTokenExchange\"]
  }" --output none
done
echo "AZURE_CLIENT_ID=$APP_ID  AZURE_GITHUB_PRINCIPAL_ID=$SP_ID"
```

**Done:** `az ad app federated-credential list --id "$APP_ID" -o table` shows two credentials.

## 7. Tell GitHub where to deploy
Keep `AZURE_ENABLED` unset until step 8 succeeds. The `demo` environment only accepts deploys from `main`.
Values that identify you are **secrets**, which GitHub masks in its public logs; the rest are variables.

```bash
echo '{"deployment_branch_policy": {"protected_branches": false, "custom_branch_policies": true}}' |
  gh api -X PUT repos/kill-aadi/smartcare/environments/demo --input - --silent
gh api -X POST repos/kill-aadi/smartcare/environments/demo/deployment-branch-policies -f name=main --silent
gh variable set AZURE_CLIENT_ID --body "$APP_ID"
gh variable set AZURE_GITHUB_PRINCIPAL_ID --body "$SP_ID"
gh variable set AZURE_TENANT_ID --body "$(az account show --query tenantId -o tsv)"
gh variable set AZURE_RESOURCE_GROUP --body rg-smartcare-demo
az account show --query id -o tsv | gh secret set AZURE_SUBSCRIPTION_ID
az ad signed-in-user show --query id -o tsv | gh secret set AZURE_OWNER_OBJECT_ID
az ad signed-in-user show --query userPrincipalName -o tsv | gh secret set AZURE_OWNER_UPN
az account show --query user.name -o tsv | gh secret set BUDGET_EMAIL
```

**Done:** `gh variable list` shows four `AZURE_*` variables; `gh secret list` shows `AZURE_SUBSCRIPTION_ID`,
`AZURE_OWNER_OBJECT_ID`, `AZURE_OWNER_UPN` and `BUDGET_EMAIL`; and
`gh api repos/kill-aadi/smartcare/environments/demo/deployment-branch-policies -q '.branch_policies[].name'`
prints `main`.

## 8. First deploy
> **Doing it by hand first?** Follow [the Portal walkthrough](01-portal-walkthrough.md) instead; it needs only
> steps 1–5 above. Come back here for the scripted deploy.

```bash
bash infra/up.sh                       # 10–15 minutes the first time (Postgres is the slow part)
bash infra/scripts/run-job.sh seed     # demo accounts and data
```

Open the URL `up.sh` prints and log in as `admin@smartcare.test` (password `demo-pass-123`). Then turn on
automatic deploys:

```bash
gh variable set AZURE_ENABLED --body true
```

**Done:** the next merge to `main` shows a green **Deploy** run that ends with `PASS: … is serving <commit>`.

### If the first deploy fails
These couldn't be checked without an account. Note what happened in the [migration log](README.md).

- **`LocationIsOfferRestricted` for PostgreSQL:** free subscriptions are sometimes refused in busy regions. Change
  `param location` in `infra/main.bicepparam` (for example to `ukwest`) and run `up.sh` again.
- **Postgres admin "principal not found":** a brand-new managed identity can take a minute to appear in Entra ID.
  Run `up.sh` again.
- **Postgres admin name rejected:** a personal account's sign-in name (`…#EXT#@…onmicrosoft.com`) may be too long
  for a Postgres role. Run `OWNER_PRINCIPAL_NAME=smartcare-owner bash infra/up.sh`.
- **The web app keeps restarting:** check whether its health probe gives up during a slow cold start
  (Portal → the container app → Revisions → System logs).

## 9. Tear down when the evidence is captured
```bash
bash infra/down.sh
```

**Done:** `az group exists -n rg-smartcare-demo` prints `false`. Nothing is billing.
