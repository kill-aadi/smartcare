"""Guards on the Azure workflows: who can trigger a deploy, and what reaches public logs."""

import yaml
from conftest import INFRA

WORKFLOWS = INFRA.parent / ".github" / "workflows"


def _load(name):
    return yaml.safe_load((WORKFLOWS / name).read_text())


def test_deploy_runs_only_for_pushes_to_this_repository():
    # workflow_run's branch filter matches the *head branch*, so a fork PR from a branch named
    # "main" would otherwise trigger a deploy of the fork's code with the Azure identity.
    condition = " ".join(_load("deploy.yml")["jobs"]["deploy"]["if"].split())

    assert "github.event.workflow_run.event == 'push'" in condition
    assert "github.event.workflow_run.head_repository.full_name == github.repository" in condition


def test_ids_that_identify_the_owner_are_secrets_not_variables():
    # Variables are printed in public Actions logs; secrets are masked.
    text = (WORKFLOWS / "deploy.yml").read_text() + (WORKFLOWS / "infra.yml").read_text()

    for name in ("AZURE_SUBSCRIPTION_ID", "AZURE_OWNER_OBJECT_ID"):
        assert f"vars.{name}" not in text
        assert f"secrets.{name}" in text


def test_what_if_comment_hides_ids():
    steps = _load("infra.yml")["jobs"]["what-if"]["steps"]
    script = next(s["run"] for s in steps if s.get("name") == "What would change")

    assert "infra/scripts/redact-ids.sh" in script


def test_redact_ids_hides_subscription_and_owner():
    import subprocess

    text = "/subscriptions/1111-sub/resourceGroups/rg/providers/x/administrators/2222-owner"
    out = subprocess.run(
        ["bash", str(INFRA / "scripts" / "redact-ids.sh")],
        input=text,
        env={
            "AZURE_SUBSCRIPTION_ID": "1111-sub",
            "OWNER_OBJECT_ID": "2222-owner",
            "PATH": "/usr/bin:/bin",
        },
        capture_output=True,
        text=True,
        check=True,
    ).stdout

    assert (
        out == "/subscriptions/<subscription>/resourceGroups/rg/providers/x/administrators/<owner>"
    )
