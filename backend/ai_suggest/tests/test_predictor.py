import importlib
import json
import logging
import shutil

import pytest

from ai_suggest.predictor import (
    CONFIDENCE_THRESHOLD,
    MAX_SYMPTOM_CHARS,
    ModelUnavailable,
    get_model,
    suggest_specializations,
)

CANONICAL = importlib.import_module("doctors.migrations.0002_seed_specializations").NAMES
SKIN = "itchy red scaly patches on my elbows and scalp"


@pytest.fixture(autouse=True)
def _fresh_model_cache():
    get_model.cache_clear()
    yield
    get_model.cache_clear()


def test_constants():
    assert (CONFIDENCE_THRESHOLD, MAX_SYMPTOM_CHARS) == (0.40, 1000)


def test_returns_three_canonical_suggestions_best_first():
    result = suggest_specializations("dry cough and fever for three days")

    assert len(result.suggestions) == 3
    probabilities = [s.probability for s in result.suggestions]
    assert probabilities == sorted(probabilities, reverse=True)
    assert all(s.name in CANONICAL for s in result.suggestions)
    assert all(round(p, 3) == p for p in probabilities)
    assert result.model_version == "1.0.0"


def test_a_skin_complaint_suggests_dermatology_confidently():
    result = suggest_specializations(SKIN)

    assert result.suggestions[0].name == "Dermatology"
    assert result.confident is True


def test_gibberish_is_not_confident():
    assert suggest_specializations("asdf qwer zxcv").confident is False


def test_k_controls_how_many(settings):
    assert len(suggest_specializations(SKIN, k=1).suggestions) == 1


def test_missing_model_file_is_model_unavailable(settings, tmp_path):
    settings.AI_MODEL_PATH = tmp_path / "missing.joblib"

    with pytest.raises(ModelUnavailable) as caught:
        suggest_specializations(SKIN)
    assert caught.value.status == 503


def test_warns_when_trained_with_another_scikit_learn(settings, tmp_path, caplog):
    source = settings.AI_MODEL_PATH
    shutil.copy(source, tmp_path / source.name)
    metadata = json.loads((source.parent / "metadata.json").read_text())
    metadata["sklearn_version"] = "0.0.1"
    (tmp_path / "metadata.json").write_text(json.dumps(metadata))
    settings.AI_MODEL_PATH = tmp_path / source.name

    with caplog.at_level(logging.WARNING, logger="ai_suggest.predictor"):
        get_model()

    assert "0.0.1" in caplog.text
