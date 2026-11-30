"""Load the dataset with each diagnosis replaced by the specialisation that treats it."""

import csv
import json
from pathlib import Path
from typing import Literal

ML_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = ML_DIR / "data" / "raw"
MAPPING_CSV = ML_DIR / "data" / "disease_to_specialization.csv"

# Must equal backend/doctors/migrations/0002_seed_specializations.py NAMES (a test checks).
CANONICAL_SPECIALIZATIONS = [
    "General Physician",
    "Dermatology",
    "Pulmonology",
    "Cardiology",
    "Neurology",
    "Orthopaedics",
    "Gastroenterology",
    "Urology",
    "Endocrinology",
    "General Surgery",
    "ENT",
    "Gynaecology",
]

Split = Literal["train", "test"]


def raw_path(split: Split, raw_dir: Path = RAW_DIR) -> Path:
    return raw_dir / f"{split}.jsonl"


def load_mapping(path: Path = MAPPING_CSV) -> dict[str, str]:
    with path.open() as fh:
        return {row["disease"]: row["specialization"] for row in csv.DictReader(fh)}


def load_split(split: Split, raw_dir: Path = RAW_DIR) -> tuple[list[str], list[str]]:
    """Return (symptom texts, specialisation labels). An unmapped diagnosis is a KeyError."""
    mapping = load_mapping()
    texts, labels = [], []
    with raw_path(split, raw_dir).open() as fh:
        for line in fh:
            row = json.loads(line)
            texts.append(row["input_text"].strip())
            labels.append(mapping[row["output_text"]])
    return texts, labels
