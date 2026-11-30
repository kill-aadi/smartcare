import json

import joblib
import numpy as np
import pytest

from smartcare_ml.train import METADATA_KEYS, train_and_evaluate

PHRASES = {
    "Dermatology": "itchy red rash on my skin with dry flaky patches",
    "Pulmonology": "short of breath with wheezing and a cough at night",
    "Neurology": "throbbing headache behind my eyes and light hurts",
    "Urology": "burning when I urinate and need to go often",
}


def _rows(n_per_class):
    texts, labels = [], []
    for label, phrase in PHRASES.items():
        for i in range(n_per_class):
            texts.append(f"{phrase} for {i + 1} days")
            labels.append(label)
    return texts, labels


@pytest.fixture
def trained(tmp_path):
    train, test = _rows(8), _rows(2)  # 32 + 8 = 40 synthetic rows
    model_dir, reports_dir = tmp_path / "model", tmp_path / "reports"
    metrics = train_and_evaluate(train, test, model_dir=model_dir, reports_dir=reports_dir)
    return model_dir, reports_dir, metrics


def test_train_smoke(trained):
    model_dir, reports_dir, metrics = trained

    model = joblib.load(model_dir / "specialization_clf.joblib")
    probabilities = model.predict_proba(["red itchy rash on my arm", "wheezing cough"])
    assert np.allclose(probabilities.sum(axis=1), 1.0)
    assert list(model.classes_) == sorted(PHRASES)

    metadata = json.loads((model_dir / "metadata.json").read_text())
    assert set(METADATA_KEYS) <= set(metadata)
    assert metadata["model_version"] == "1.0.0"
    assert (metadata["n_train"], metadata["n_test"]) == (32, 8)
    assert metadata["labels"] == sorted(PHRASES)
    assert 0 <= metadata["test_accuracy"] <= 1 and 0 <= metadata["test_macro_f1"] <= 1


def test_reports_are_written(trained):
    _, reports_dir, metrics = trained

    saved = json.loads((reports_dir / "metrics.json").read_text())
    assert saved["test_accuracy"] == metrics["test_accuracy"]
    assert "per_class" in saved
    assert (reports_dir / "confusion_matrix.png").read_bytes()[:4] == b"\x89PNG"


def test_backend_pins_the_same_scikit_learn_version():
    import re
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]

    def pin(path):
        found = re.search(r'"scikit-learn==([^"]+)"', (root / path).read_text())
        return found and found.group(1)

    assert pin("ml/pyproject.toml") == pin("backend/pyproject.toml") is not None
