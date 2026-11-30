import ast
import csv
import json
from pathlib import Path

import pytest

from scripts import download_data
from smartcare_ml.data import (
    CANONICAL_SPECIALIZATIONS,
    MAPPING_CSV,
    load_mapping,
    load_split,
    raw_path,
)

REPO = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module", autouse=True)
def _raw_data():
    download_data.ensure()  # downloads once (verified by SHA-256), then reuses data/raw/


def _raw_labels(split):
    with raw_path(split).open() as fh:
        return {json.loads(line)["output_text"] for line in fh}


@pytest.mark.parametrize("split", ["train", "test"])
def test_every_dataset_disease_is_mapped(split):
    assert _raw_labels(split) <= set(load_mapping())


def test_every_mapped_specialisation_is_canonical():
    assert set(load_mapping().values()) <= set(CANONICAL_SPECIALIZATIONS)


def test_every_mapping_row_explains_itself():
    with MAPPING_CSV.open() as fh:
        rows = list(csv.DictReader(fh))
    assert [*rows[0]] == ["disease", "specialization", "reason"]
    assert all(row["reason"].strip() for row in rows)
    assert len({row["disease"] for row in rows}) == len(rows)


def test_canonical_list_matches_the_backend_data_migration():
    # Parsed, not imported: the migration imports Django, which the ml environment doesn't have.
    path = REPO / "backend/doctors/migrations/0002_seed_specializations.py"
    tree = ast.parse(path.read_text())
    names = next(
        ast.literal_eval(node.value)
        for node in tree.body
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "NAMES"
    )

    assert CANONICAL_SPECIALIZATIONS == names


@pytest.mark.parametrize("split, size", [("train", 853), ("test", 212)])
def test_load_split_returns_aligned_texts_and_specialisations(split, size):
    texts, labels = load_split(split)

    assert len(texts) == len(labels) == size
    assert all(text.strip() for text in texts)
    assert set(labels) <= set(CANONICAL_SPECIALIZATIONS)


def test_download_refuses_a_file_with_the_wrong_checksum(tmp_path):
    bad = tmp_path / "train.jsonl"
    bad.write_text('{"input_text": "tampered", "output_text": "x"}\n')

    with pytest.raises(download_data.ChecksumMismatch):
        download_data.verify(bad, download_data.FILES["train.jsonl"])
