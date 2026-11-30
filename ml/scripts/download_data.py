"""Download the symptom-to-diagnosis dataset into ml/data/raw/ and verify it.

Dataset: gretelai/symptom_to_diagnosis on Hugging Face (Apache-2.0), pinned to one revision so
the bytes never change underneath the model card's numbers.

Run: `uv run python -m scripts.download_data`.
"""

import hashlib
import urllib.request
from pathlib import Path

REPO = "gretelai/symptom_to_diagnosis"
REVISION = "722cfb0e11f8ae37339c7f573b5e10429b94df49"
BASE_URL = f"https://huggingface.co/datasets/{REPO}/resolve/{REVISION}"
FILES = {  # file name -> SHA-256 of the pinned revision
    "train.jsonl": "9b8ff27dab30cdeb194d6581dcebffe0d91e21921f974f091736c1f25cad283c",
    "test.jsonl": "7581c68031d7433fcce22c9aac08f35595b67402ceef92a7dd7336207f3b6195",
}
RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"


class ChecksumMismatch(Exception):
    pass


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(path: Path, expected: str) -> None:
    actual = sha256(path)
    if actual != expected:
        raise ChecksumMismatch(f"{path.name}: expected SHA-256 {expected}, got {actual}")


def ensure(raw_dir: Path = RAW_DIR) -> None:
    """Download any missing file, then verify every file's checksum."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    for name, expected in FILES.items():
        path = raw_dir / name
        if not path.exists():
            tmp = path.with_suffix(".part")
            with urllib.request.urlopen(f"{BASE_URL}/{name}", timeout=60) as response:
                tmp.write_bytes(response.read())
            verify(tmp, expected)
            tmp.rename(path)
        verify(path, expected)


if __name__ == "__main__":
    ensure()
    print(f"OK: {', '.join(FILES)} in {RAW_DIR} (revision {REVISION[:7]}, SHA-256 verified)")
