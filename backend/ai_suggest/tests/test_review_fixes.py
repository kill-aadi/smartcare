import json
import re
import shutil
from pathlib import Path

import pytest
import sklearn
from django.apps import apps
from django.conf import settings as django_settings

from ai_suggest.predictor import ModelUnavailable, get_model


@pytest.fixture(autouse=True)
def _fresh_model_cache():
    get_model.cache_clear()
    yield
    get_model.cache_clear()


@pytest.fixture
def model_copy(settings, tmp_path):
    source = Path(django_settings.AI_MODEL_PATH)
    shutil.copy(source, tmp_path / source.name)
    shutil.copy(source.parent / "metadata.json", tmp_path / "metadata.json")
    settings.AI_MODEL_PATH = tmp_path / source.name
    return tmp_path / source.name


def test_missing_metadata_is_model_unavailable(model_copy):
    (model_copy.parent / "metadata.json").unlink()

    with pytest.raises(ModelUnavailable):
        get_model()


def test_unreadable_model_file_is_model_unavailable(model_copy):
    model_copy.write_bytes(b"not a pickle")

    with pytest.raises(ModelUnavailable):
        get_model()


def test_a_broken_model_does_not_stop_django_starting(model_copy, settings, caplog):
    model_copy.write_bytes(b"not a pickle")
    settings.AI_WARM_ON_STARTUP = True

    apps.get_app_config("ai_suggest").ready()  # must log, not raise

    assert "AI model" in caplog.text


def test_shipped_model_matches_the_installed_and_pinned_scikit_learn():
    metadata = json.loads(
        (Path(django_settings.AI_MODEL_PATH).parent / "metadata.json").read_text()
    )
    pyproject = (Path(django_settings.BASE_DIR) / "pyproject.toml").read_text()
    pinned = re.search(r'"scikit-learn==([^"]+)"', pyproject).group(1)

    assert metadata["sklearn_version"] == sklearn.__version__ == pinned
