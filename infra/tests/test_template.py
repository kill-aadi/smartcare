"""Invariants the demo environment must keep: passwordless, private, scale-to-zero, capped cost."""

import re

from conftest import INFRA, all_templates, modules, resources


def _one(template, type_):
    found = resources(template, type_)
    assert len(found) == 1, f"expected one {type_}, found {len(found)}"
    return found[0]


def test_registry_has_no_admin_user(template):
    acr = _one(template, "Microsoft.ContainerRegistry/registries")

    assert acr["properties"]["adminUserEnabled"] is False
    assert acr["sku"]["name"] == "Standard"  # the tier the free account covers


def test_postgres_is_entra_only_b1ms_v16(template):
    pg = _one(template, "Microsoft.DBforPostgreSQL/flexibleServers")

    assert pg["sku"] == {"name": "Standard_B1ms", "tier": "Burstable"}
    assert pg["properties"]["version"] == "16"
    assert pg["properties"]["authConfig"]["passwordAuth"] == "Disabled"
    assert pg["properties"]["authConfig"]["activeDirectoryAuth"] == "Enabled"


def test_storage_denies_shared_keys_and_public_blobs(template):
    account = _one(template, "Microsoft.Storage/storageAccounts")
    container = _one(template, "Microsoft.Storage/storageAccounts/blobServices/containers")

    assert account["properties"]["allowSharedKeyAccess"] is False
    assert account["properties"]["allowBlobPublicAccess"] is False
    assert container["properties"]["publicAccess"] == "None"


def test_web_app_scales_to_zero_and_probes_healthz(template):
    app = _one(template, "Microsoft.App/containerApps")
    (container,) = app["properties"]["template"]["containers"]

    assert app["properties"]["template"]["scale"]["minReplicas"] == 0
    assert app["properties"]["configuration"]["ingress"]["allowInsecure"] is False
    assert sorted(p["type"] for p in container["probes"]) == ["Liveness", "Readiness"]
    assert {p["httpGet"]["path"] for p in container["probes"]} == {"/healthz"}


def test_migrations_run_as_a_job_not_at_startup(template):
    app = _one(template, "Microsoft.App/containerApps")
    (container,) = app["properties"]["template"]["containers"]
    jobs = modules(template)["apps"]["properties"]["template"]["variables"]["jobs"]

    assert "command" not in container and "args" not in container  # the image's gunicorn CMD
    commands = {job["name"]: job["command"] for job in jobs}
    assert ["python", "manage.py", "migrate", "--noinput"] in commands.values()


def test_log_analytics_daily_cap(template):
    law = _one(template, "Microsoft.OperationalInsights/workspaces")

    assert law["properties"]["workspaceCapping"]["dailyQuotaGb"] == "[json('0.3')]"


def test_budget_is_10(template):
    _one(template, "Microsoft.Consumption/budgets")

    assert modules(template)["budget"]["properties"]["parameters"]["amount"]["value"] == 10


def test_no_secure_param_has_a_default(template):
    for tmpl in all_templates(template):
        for name, param in tmpl.get("parameters", {}).items():
            if param["type"].lower() in {"securestring", "secureobject"}:
                assert "defaultValue" not in param, name


def test_keyvault_creates_no_secret(template):
    assert resources(template, "Microsoft.KeyVault/vaults/secrets") == []


def test_param_file_holds_no_personal_data():
    params = dict(
        re.findall(r"^param (\w+) = (.+)$", (INFRA / "main.bicepparam").read_text(), re.MULTILINE)
    )

    assert params.pop("location") == "'uksouth'"
    # Everything else is read at deploy time, so no name, email or ID is committed.
    assert all(value.startswith("readEnvironmentVariable(") for value in params.values()), params


def test_postgres_children_are_created_one_at_a_time(template):
    # Flexible Server rejects concurrent changes ("another operation is in progress"): the database,
    # both admins and the firewall rule must form one dependsOn chain.
    children = {
        r["type"].rsplit("/", 1)[1]: r
        for r in resources(template, "Microsoft.DBforPostgreSQL/flexibleServers/databases")
        + resources(template, "Microsoft.DBforPostgreSQL/flexibleServers/firewallRules")
    }
    admins = resources(template, "Microsoft.DBforPostgreSQL/flexibleServers/administrators")
    waits = [len(r.get("dependsOn", [])) for r in [*admins, *children.values()]]

    # Each child waits for the server plus the previous child, except the first, which waits only
    # for the server.
    assert sorted(waits) == [1, 2, 2, 2]


def test_budget_start_date_is_fixed_by_the_caller(template):
    # A budget's start date can't change after creation, so it must not follow the deploy date.
    budget = modules(template)["budget"]
    start = budget["properties"]["template"]["parameters"]["startDate"]

    assert "defaultValue" not in start
    assert (
        budget["properties"]["parameters"]["startDate"]["value"]
        == "[parameters('budgetStartDate')]"
    )
