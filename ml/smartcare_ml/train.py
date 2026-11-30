"""Train and evaluate the symptom -> specialisation classifier.

`uv run python -m smartcare_ml.train --out ../backend/ai_suggest/model` fits on the dataset's train
split, scores the held-out test split, and writes the model, its metadata and the reports.
"""

import argparse
import datetime as dt
import json
from pathlib import Path

import joblib
import matplotlib
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    ConfusionMatrixDisplay,
    accuracy_score,
    classification_report,
    f1_score,
)
from sklearn.pipeline import Pipeline

from smartcare_ml.data import ML_DIR, load_split

matplotlib.use("Agg")  # files only, no window
import matplotlib.pyplot as plt  # noqa: E402

MODEL_VERSION = "1.0.0"
MODEL_FILE = "specialization_clf.joblib"
DATASET = "gretelai/symptom_to_diagnosis@722cfb0 (Apache-2.0)"
METADATA_KEYS = (
    "model_version",
    "trained_at",
    "sklearn_version",
    "dataset",
    "labels",
    "test_accuracy",
    "test_macro_f1",
    "n_train",
    "n_test",
)

Rows = tuple[list[str], list[str]]


def build_pipeline() -> Pipeline:
    return Pipeline(
        [
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)),
            ("clf", LogisticRegression(max_iter=2000, class_weight="balanced")),
        ]
    )


def train_and_evaluate(train: Rows, test: Rows, *, model_dir: Path, reports_dir: Path) -> dict:
    (x_train, y_train), (x_test, y_test) = train, test
    model = build_pipeline().fit(x_train, y_train)
    predicted = model.predict(x_test)
    labels = [str(label) for label in model.classes_]

    metrics = {
        "test_accuracy": round(accuracy_score(y_test, predicted), 4),
        "test_macro_f1": round(f1_score(y_test, predicted, average="macro"), 4),
        "n_train": len(x_train),
        "n_test": len(x_test),
    }
    metadata = {
        "model_version": MODEL_VERSION,
        "trained_at": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        "sklearn_version": sklearn.__version__,
        "dataset": DATASET,
        "labels": labels,
        **metrics,
    }

    model_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, model_dir / MODEL_FILE, compress=3)
    (model_dir / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")

    report = classification_report(y_test, predicted, output_dict=True, zero_division=0)
    per_class = {
        label: {key: round(report[label][key], 4) for key in ("precision", "recall", "f1-score")}
        | {"support": int(report[label]["support"])}
        for label in labels
        if label in report
    }
    (reports_dir / "metrics.json").write_text(
        json.dumps({**metrics, "per_class": per_class}, indent=2) + "\n"
    )
    _plot_confusion_matrix(y_test, predicted, labels, reports_dir / "confusion_matrix.png")
    return metrics


def _plot_confusion_matrix(y_true, y_pred, labels, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(9, 8))
    ConfusionMatrixDisplay.from_predictions(
        y_true, y_pred, labels=labels, ax=ax, xticks_rotation=45, colorbar=False, cmap="Blues"
    )
    ax.set_title("Held-out test set: true vs predicted specialisation")
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="directory for the model files")
    parser.add_argument("--reports", type=Path, default=ML_DIR / "reports")
    args = parser.parse_args()

    metrics = train_and_evaluate(
        load_split("train"), load_split("test"), model_dir=args.out, reports_dir=args.reports
    )
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
