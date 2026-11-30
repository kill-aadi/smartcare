"""Load the symptom -> specialisation classifier (trained in ml/) and ask it for suggestions."""

import functools
import json
import logging
from dataclasses import dataclass
from pathlib import Path

import joblib
import sklearn
from django.conf import settings

from core.exceptions import DomainError

logger = logging.getLogger(__name__)

CONFIDENCE_THRESHOLD = (
    0.40  # below this the app says "We're not sure — consider a General Physician."
)
MAX_SYMPTOM_CHARS = 1000


class ModelUnavailable(DomainError):
    code = "model_unavailable"
    status = 503


@dataclass(frozen=True)
class Suggestion:
    name: str
    probability: float


@dataclass(frozen=True)
class SuggestionResult:
    suggestions: list[Suggestion]
    confident: bool
    model_version: str


@dataclass(frozen=True)
class LoadedModel:
    pipeline: object  # sklearn Pipeline with predict_proba and classes_
    version: str


@functools.cache
def get_model() -> LoadedModel:
    """Load once per process (warmed at start-up by AiSuggestConfig.ready)."""
    path = Path(settings.AI_MODEL_PATH)
    try:
        metadata = json.loads((path.parent / "metadata.json").read_text())
        pipeline = joblib.load(path)
        version = metadata["model_version"]
    except Exception as error:  # missing, truncated or incompatible files: degrade to a 503
        logger.warning("Can't load the AI model from %s: %r", path, error)
        raise ModelUnavailable("The suggestion model isn't available right now.") from error
    if metadata.get("sklearn_version") != sklearn.__version__:
        logger.warning(
            "Model trained with scikit-learn %s but %s is installed; retrain or pin the same one.",
            metadata.get("sklearn_version"),
            sklearn.__version__,
        )
    return LoadedModel(pipeline=pipeline, version=version)


def suggest_specializations(text: str, k: int = 3) -> SuggestionResult:
    model = get_model()
    probabilities = model.pipeline.predict_proba([text])[0]
    ranked = sorted(
        zip(model.pipeline.classes_, probabilities, strict=True), key=lambda pair: -pair[1]
    )[:k]
    suggestions = [Suggestion(str(name), round(float(p), 3)) for name, p in ranked]
    return SuggestionResult(
        suggestions=suggestions,
        confident=bool(ranked[0][1] >= CONFIDENCE_THRESHOLD),  # a plain bool, not numpy's
        model_version=model.version,
    )
