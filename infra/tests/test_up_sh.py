"""infra/up.sh against a fake `az` that records each call (no Azure involved)."""

import os
import subprocess
import textwrap

import pytest
from conftest import INFRA

FAKE_AZ = textwrap.dedent(
    """\
    #!/usr/bin/env bash
    echo "$* | BUDGET_START_DATE=${BUDGET_START_DATE:-} DEPLOY_APPS=${DEPLOY_APPS:-}" >> "$AZ_LOG"
    case "$*" in
      "account show --query user.name -o tsv") echo owner@example.test ;;
      "ad signed-in-user show"*) printf 'oid-1\\towner@example.test\\n' ;;
      "ad sp list"*) echo "" ;;
      "consumption budget show"*) [ -n "$EXISTING_BUDGET" ] && echo "$EXISTING_BUDGET" || exit 3 ;;
      "containerapp job show"*) [ -n "$JOB_EXISTS" ] || exit 3 ;;
      "deployment group show"*keyVaultName*) echo kv-test ;;
      "deployment group show"*migrateJobName*) echo caj-smartcare-migrate ;;
      "deployment group show"*webUrl*) echo https://web.example ;;
      "deployment group show"*) echo value ;;
      "containerapp job start"*) echo exec-1 ;;
      "containerapp job execution show"*) echo Succeeded ;;
    esac
    exit 0
    """
)


def run_up(tmp_path, **env):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "az").write_text(FAKE_AZ)
    (bin_dir / "az").chmod(0o755)
    log = tmp_path / "az.log"
    log.touch()
    result = subprocess.run(
        ["bash", str(INFRA / "up.sh")],
        check=False,  # the assert below shows the output
        env={
            **os.environ,
            "PATH": f"{bin_dir}:{os.environ['PATH']}",
            "AZ_LOG": str(log),
            "WEB_IMAGE": "acr.example/smartcare-web:abc1234",  # skip the image build
            "EXISTING_BUDGET": "",
            "JOB_EXISTS": "",
            **env,
        },
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return log.read_text().splitlines()


def _index(calls, prefix, nth=0):
    matches = [i for i, call in enumerate(calls) if call.startswith(prefix)]
    return matches[nth]


def test_rerun_migrates_before_the_web_app_switches(tmp_path):
    calls = run_up(tmp_path, JOB_EXISTS="1")

    apps_deploy = _index(calls, "deployment group create", nth=1)
    assert _index(calls, "containerapp job start") < apps_deploy
    assert "DEPLOY_APPS=true" in calls[apps_deploy]


def test_first_run_migrates_once_the_job_exists(tmp_path):
    calls = run_up(tmp_path)

    assert _index(calls, "deployment group create", nth=1) < _index(calls, "containerapp job start")


@pytest.mark.parametrize(
    ("existing", "expected"),
    [("2026-12-01T00:00:00Z", "2026-12-01"), ("", None)],
)
def test_budget_keeps_its_start_date(tmp_path, existing, expected):
    calls = run_up(tmp_path, EXISTING_BUDGET=existing)

    deploys = [c for c in calls if c.startswith("deployment group create")]
    dates = {c.split("BUDGET_START_DATE=")[1].split()[0] for c in deploys}
    if expected is None:  # a new budget starts this month
        expected = subprocess.run(
            ["date", "-u", "+%Y-%m-01"], capture_output=True, text=True, check=True
        ).stdout.strip()
    assert dates == {expected}
