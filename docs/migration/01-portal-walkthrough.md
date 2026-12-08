# First deploy by hand: the Azure Portal walkthrough

You build the SmartCare demo yourself in the Azure Portal, one resource at a time, so you see every setting.
Afterwards you rebuild the same thing with Bicep (`infra/up.sh`) and compare the two. Both are written up in the
[migration log](README.md): doing it by hand teaches the pieces; the code makes it repeatable.

**Time:** about 2–3 hours, much of it waiting for PostgreSQL. **Cost:** inside the free account's credit;
step 13 deletes everything.

**Before you start:** do steps 1–5 of [the account checklist](00-azure-account.md): sign-up, MFA, the £10 budget,
`az login`, resource providers. Steps 6–7 (GitHub sign-in) aren't needed for this walkthrough.

## What you'll build

```
                  Internet (HTTPS)
                        │
             ┌──────────▼──────────┐   pulls image    ┌────────────────────┐
             │ Container App       │◄─────────────────│ Container registry │
             │ ca-smartcare-web    │                  └────────────────────┘
             │ + jobs: migrate,seed│   reads secret   ┌────────────────────┐
             │                     │◄─────────────────│ Key Vault          │
             │ identity:           │                  └────────────────────┘
             │ id-smartcare-web    │   SQL (token)    ┌────────────────────┐
             │                     │─────────────────►│ PostgreSQL B1ms    │
             │                     │   files          └────────────────────┘
             │                     │─────────────────►┌────────────────────┐
             └──────────┬──────────┘                  │ Storage: media     │
                        │ logs                        └────────────────────┘
             ┌──────────▼──────────┐
             │ Log Analytics       │
             └─────────────────────┘
```

**The idea to hold on to:** the app has its own identity, `id-smartcare-web`. Instead of passwords, you give that
identity *roles*:
- pull images (**AcrPull**);
- read the secret (**Key Vault Secrets User**);
- read and write files (**Storage Blob Data Contributor**);
- sign in to the database (**Entra admin**).

Most of the steps below are "create a thing, then give the identity a role on it".

**Names:** the registry, Key Vault and storage account need names that are unique across all of Azure. Where
you see `<you>`, add something short and unique, like your initials and a number (`mi42`).

**Tick off as you go:** every step ends with a ✅ check. Don't move on until it passes.

---

## 1. Resource group (2 min)
A resource group is the folder that holds everything. Deleting it deletes everything inside.

1. Portal search bar → **Resource groups** → **+ Create**.
2. Subscription: yours. Name: `rg-smartcare-portal`. Region: **(Europe) UK South**.
3. **Review + create** → **Create**.

✅ `rg-smartcare-portal` appears in the list.

> Every resource below goes in this group, in **UK South**.

## 2. Start PostgreSQL first (it takes 10–15 minutes)
Start the slowest resource now, and do steps 3–7 while it's being created.

1. Search **Azure Database for PostgreSQL flexible servers** → **+ Create**.
2. **Basics**:
   - Server name: `psql-smartcare-<you>`.
   - Region: UK South.
   - PostgreSQL version: **16**.
   - Workload type: **Development**.
   - **Compute + storage → Configure server**: **Burstable, Standard_B1ms**, storage **32 GiB**, Performance tier
     default, **High availability: off**, backup retention **7 days**. Look for the "free" note; B1ms is the size
     the free account covers.
   - Authentication: **Microsoft Entra authentication only**. Under *Microsoft Entra administrator*, click
     **Set admin** and pick **yourself**.
3. **Networking**:
   - Connectivity: **Public access (allowed IP addresses)**.
   - Tick **Allow public access from any Azure service within Azure to this server**. That's how the Container
     App reaches it. Private networking is out of scope for the demo.
   - Don't add your own IP; you won't connect from your Mac.
4. **Review + create** → **Create**. Leave it running and carry on.

> If it fails with **`LocationIsOfferRestricted`**, free accounts are sometimes refused in busy regions. Use
> **UK West** for PostgreSQL only and carry on.

## 3. Log Analytics workspace (3 min)
This is where the Container App's logs go.

1. Search **Log Analytics workspaces** → **+ Create**. Name: `log-smartcare-portal`. **Create**.
2. When it's ready, open it → **Usage and estimated costs** → **Daily cap** → **On**, **0.3 GB/day** → **OK**.
   This is a cost guard.

✅ The daily cap shows 0.3 GB.

## 4. The app's identity (2 min)
1. Search **Managed Identities** → **+ Create**. Name: `id-smartcare-web`. **Create**.

✅ Open it and note its **Client ID**; you'll need it in step 9.

## 5. Container registry: where the app's image lives (5 min)
1. Search **Container registries** → **+ Create**. Name: `acrsmartcare<you>`. Pricing plan: **Standard** (the free
   account covers one Standard registry for 12 months). **Create**.
2. Open it → **Settings → Access keys**: check **Admin user** is **off**. Nobody uses a registry password.
3. **Access control (IAM)** → **+ Add → Add role assignment** → role **AcrPull** → **Next** → *Assign access to*
   **Managed identity** → **+ Select members** → `id-smartcare-web` → **Review + assign**.

✅ IAM → **Role assignments** lists `id-smartcare-web` as AcrPull.

## 6. Key Vault and the Django secret key (7 min)
1. Search **Key vaults** → **+ Create**. Name: `kv-smartcare-<you>`. Pricing tier: Standard. Soft-delete:
   **7 days**, purge protection **disabled**. **Access configuration**: **Azure role-based access control**.
   **Create**.
2. Open it → **Access control (IAM)** → **Add role assignment**:
   - **Key Vault Secrets Officer** → *User, group or service principal* → **yourself**. This lets you create the
     secret.
   - **Key Vault Secrets User** → *Managed identity* → `id-smartcare-web`. This lets the app read it.
3. Make a key on your Mac. It's printed once; copy it, and don't save or share it:
   ```bash
   python3 -c 'import secrets; print(secrets.token_urlsafe(50))'
   ```
4. Key Vault → **Objects → Secrets** → **+ Generate/Import**. Name: `django-secret-key`. Secret value: paste.
   **Create**. If it says you don't have permission, wait a minute (role assignments take a moment) and retry.
5. Open the secret and copy its **Secret Identifier** without the version at the end, like
   `https://kv-smartcare-<you>.vault.azure.net/secrets/django-secret-key`.

✅ The secret is listed as Enabled.

## 7. Storage for uploaded files (5 min)
1. Search **Storage accounts** → **+ Create**. Name: `stsmartcare<you>`. Performance **Standard**, redundancy
   **LRS**.
2. **Advanced**:
   - **Allow enabling anonymous access on individual containers**: **off**.
   - **Enable storage account key access**: **off**. The app signs in with its identity, not a key.
   - Minimum TLS **1.2**.
3. **Create**. Open it → **Data storage → Containers** → **+ Container** → name `media`, anonymous access
   **Private**.
4. **Access control (IAM)** → **Storage Blob Data Contributor** → *Managed identity* → `id-smartcare-web`.

✅ The container `media` is listed as Private.

## 8. Finish PostgreSQL: the database and the app's sign-in
When the server from step 2 shows **Deployment succeeded**:

1. Open the server → **Settings → Databases** → **+ Add** → `smartcare` → **Save**.
2. **Security → Authentication** → **+ Add Microsoft Entra administrators** → pick the managed identity
   `id-smartcare-web` → **Save**. Now the app can sign in with its identity, and no password exists anywhere. Why
   the app is an admin: [ADR 0011](../adr/0011-passwordless-postgres-admins.md).
3. **Overview** → copy the **Server name**, like `psql-smartcare-<you>.postgres.database.azure.com`.

✅ **Authentication** lists two admins: you and `id-smartcare-web`.

## 9. Put the app's image in the registry (10 min, terminal)
The Portal can't build an image from your code, so this is the one terminal step. On your Mac, in the repo:

```bash
az acr login -n acrsmartcare<you>
VERSION="$(git rev-parse --short HEAD)"
docker buildx build --platform linux/amd64 --target prod --build-arg APP_VERSION="$VERSION" \
  -t acrsmartcare<you>.azurecr.io/smartcare-web:"$VERSION" --push backend
echo "$VERSION"
```

`--platform linux/amd64` matters: your Mac is ARM, but Azure runs these images on x86.

✅ Registry → **Services → Repositories** → `smartcare-web` shows a tag equal to the printed version.

## 10. The Container App (20 min)
You create it with Microsoft's sample image first, to get its web address, then switch it to SmartCare.

**Create:**
1. Search **Container Apps** → **+ Create** → **Container App**.
2. **Basics**: name `ca-smartcare-web`. Container Apps environment: **Create new** → name `cae-smartcare-portal`,
   plan **Consumption only** → **Monitoring** tab: Log Analytics → `log-smartcare-portal` → **Create**.
3. **Container**: tick **Use quickstart image**.
4. **Ingress**: enabled, **Accepting traffic from anywhere**, ingress type HTTP, **Target port 80** for now (the
   sample listens on 80).
5. **Review + create** → **Create**.

**Give it the identity:**

6. Open the app → **Settings → Identity → User assigned** → **+ Add** → `id-smartcare-web` → **Add**.
7. **Settings → Registries** (or the **Container** blade's registry settings) → add `acrsmartcare<you>.azurecr.io`
   with **Managed identity** `id-smartcare-web`.
8. **Settings → Secrets** → **+ Add**: key `django-secret-key`, type **Key Vault reference**, URL from step 6.5,
   identity `id-smartcare-web` → **Add**.

**Switch to SmartCare:**

9. **Overview** → copy the **Application Url** host, like `ca-smartcare-web.<random>.uksouth.azurecontainerapps.io`.
10. **Application → Containers** → **Edit and deploy** → click the container:
    - Image source **Azure Container Registry**, registry `acrsmartcare<you>`, image `smartcare-web`, tag from
      step 9.
    - CPU **0.5**, memory **1 Gi**.
    - **Environment variables**:

      | Name | Source | Value |
      |---|---|---|
      | `SECRET_KEY` | Reference a secret | `django-secret-key` |
      | `DEBUG` | Manual | `false` |
      | `HTTPS` | Manual | `true` |
      | `ALLOWED_HOSTS` | Manual | the host from step 9 (no `https://`) |
      | `DB_AUTH` | Manual | `entra` |
      | `PGHOST` | Manual | server name from step 8.3 |
      | `PGDATABASE` | Manual | `smartcare` |
      | `PGUSER` | Manual | `id-smartcare-web` |
      | `AZURE_CLIENT_ID` | Manual | the identity's Client ID (step 4) |
      | `MEDIA_STORAGE` | Manual | `azure` |
      | `AZURE_STORAGE_ACCOUNT` | Manual | `stsmartcare<you>` |
      | `STATIC_STORAGE` | Manual | `manifest` |

    - **Health probes**: add **Liveness** and **Readiness**, both HTTP GET on path `/healthz`, port `8000`.
    - **Save**. Then on the **Scale** tab: min replicas **0**, max **2**. **Create** (a new revision).
11. **Settings → Ingress** → **Target port 8000** → **Save**.

✅ Open `https://<host>/healthz` and you see `{"status": "ok", "version": "<your version>"}`. The first request
after idle can take up to a minute: the app scales to zero when nobody's using it. The home page won't work yet,
because the database has no tables. That's step 11.

> **If it keeps restarting:** open **Revisions and replicas** → the revision → **Console logs** / **System
> logs**. The usual cause is a mistyped environment variable.

## 11. Jobs: create the tables, then the demo data (15 min)
A job is a container that runs once and stops, using the same image and settings as the app.

1. Search **Container App Jobs** → **+ Create**. Name `caj-smartcare-migrate`, environment
   `cae-smartcare-portal`, trigger type **Manual**, replica timeout **600**, retry limit **0**.
2. **Container**: image from your registry (same tag). Command override: `python`. Arguments override:
   `manage.py, migrate, --noinput` (comma-separated). CPU 0.5 / 1 Gi.
3. After creating, give it the same **Identity**, **Registries** and **Secrets** as the app (steps 10.6–10.8). Then
   **Containers → Edit** and add the same environment variables as the table in step 10.
4. **Overview** → **Run now** → **Execution history** → wait for **Succeeded** (about 1 minute). Logs: click the
   execution → **Console logs**.
5. Repeat for `caj-smartcare-seed` with arguments `manage.py, seed_demo`, and run it once.

✅ Both executions show **Succeeded**.

## 12. Try it (10 min)
1. Open `https://<host>/`, the landing page. Log in as `admin@smartcare.test` / `demo-pass-123`.
2. Register a test hospital with a licence file. As admin, open its licence. That proves Blob storage works through
   the identity.
3. Point the Android app at it:
   `flutter run --dart-define=API_BASE_URL=https://<host>`.
4. Look around:
   - Container App → **Monitoring → Log stream**.
   - Log Analytics → **Logs** → run `ContainerAppConsoleLogs_CL | take 50`.
   - **Cost Management → Cost analysis** for your subscription.

Take screenshots of each resource's Overview, the running site and the logs for the migration log.

> While it's running, anyone with the URL can log in with the documented demo password (issue #61). Share the URL
> only while you're demoing, and do step 13 afterwards.

## 13. Tear down (5 min)
1. **Resource groups** → `rg-smartcare-portal` → **Delete resource group** → type the name → **Delete**.
2. Key Vault keeps deleted vaults for 7 days. To free the name: **Key vaults** → **Manage deleted vaults** →
   `kv-smartcare-<you>` → **Purge**.

✅ `rg-smartcare-portal` is gone, and Cost analysis stops growing the next day.

## 14. Then: the same thing as code
Now run the Bicep version into its own group and compare it with what you clicked:

```bash
bash infra/up.sh                       # creates rg-smartcare-demo
bash infra/scripts/run-job.sh seed
```

Open both resource groups side by side if you kept the manual one; otherwise compare against your screenshots.
Each resource you made by hand is in `infra/modules/*.bicep`, with the same settings written down.

Then `bash infra/down.sh`. Note in the [migration log](README.md) what was easy, what was confusing and what broke.
