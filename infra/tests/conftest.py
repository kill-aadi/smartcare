"""Compile infra/main.bicep once and expose helpers over the ARM JSON. Needs the Azure CLI's Bicep
(`az bicep install`), no Azure login."""

import json
import subprocess
from pathlib import Path

import pytest

INFRA = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def template() -> dict:
    out = subprocess.run(
        ["az", "bicep", "build", "--file", str(INFRA / "main.bicep"), "--stdout"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return json.loads(out)


def _as_list(resources) -> list[dict]:
    return list(resources.values()) if isinstance(resources, dict) else list(resources or [])


def modules(template: dict) -> dict[str, dict]:
    """Module name -> its nested deployment (properties.template / properties.parameters)."""
    return {
        r["name"]: r
        for r in _as_list(template["resources"])
        if r["type"] == "Microsoft.Resources/deployments"
    }


def resources(template: dict, type_: str) -> list[dict]:
    """Every resource of `type_`, in main.bicep or any module."""
    found = [r for r in _as_list(template["resources"]) if r["type"] == type_]
    for module in modules(template).values():
        found += resources(module["properties"]["template"], type_)
    return found


def all_templates(template: dict) -> list[dict]:
    return [template] + [m["properties"]["template"] for m in modules(template).values()]
