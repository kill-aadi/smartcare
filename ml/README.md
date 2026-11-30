# SmartCare ML: symptom → specialisation

This folder trains the small classifier behind SmartCare's "which kind of doctor should I see?" suggestion. It is
its own Python project (`uv`), separate from the Django backend, which only loads the finished model file.

> **Not medical advice.** SmartCare suggests which kind of doctor to see; it does not diagnose. In an emergency,
> contact your local emergency number.

_The model card (accuracy, confusion matrix, limitations) is added when the model is trained._

## Dataset

| | |
|---|---|
| Name | [`gretelai/symptom_to_diagnosis`](https://huggingface.co/datasets/gretelai/symptom_to_diagnosis) (Hugging Face) |
| Licence | Apache-2.0: use and redistribution permitted |
| Revision used | `722cfb0e11f8ae37339c7f573b5e10429b94df49` |
| Size | 1,065 English symptom descriptions, 22 diagnoses; 853 train / 212 test (the dataset's own split) |
| Origin | Adapted by Gretel from the Kaggle [Symptom2Disease](https://www.kaggle.com/datasets/niyarrbarman/symptom2disease) dataset; the descriptions were rewritten by an LLM into patient-style language and contain no personal data |
| Citation | Gretel.ai, *symptom_to_diagnosis* (dataset), Hugging Face, revision 722cfb0 |

The raw files aren't committed. `scripts/download_data.py` fetches them into `data/raw/` (git-ignored) from the
pinned revision and refuses them unless their SHA-256 matches:

| File | SHA-256 |
|---|---|
| `train.jsonl` | `9b8ff27dab30cdeb194d6581dcebffe0d91e21921f974f091736c1f25cad283c` |
| `test.jsonl` | `7581c68031d7433fcce22c9aac08f35595b67402ceef92a7dd7336207f3b6195` |

## From diagnosis to specialisation

SmartCare suggests a **specialisation**, not a diagnosis. Each of the 22 diagnoses is mapped to the one of the 12
canonical specialisations that would usually see that patient first, in
[`data/disease_to_specialization.csv`](data/disease_to_specialization.csv) (with a one-line reason per row):

| Specialisation | Diagnoses |
|---|---|
| General Physician | allergy, chicken pox, common cold, dengue, malaria, typhoid |
| Dermatology | drug reaction, fungal infection, impetigo, psoriasis |
| Gastroenterology | gastroesophageal reflux disease, jaundice, peptic ulcer disease |
| Orthopaedics | arthritis, cervical spondylosis |
| Pulmonology | bronchial asthma, pneumonia |
| Cardiology | hypertension |
| Endocrinology | diabetes |
| General Surgery | varicose veins |
| Neurology | migraine |
| Urology | urinary tract infection |
| ENT, Gynaecology | _none: the dataset has no ENT or gynaecological conditions, so the model never suggests them_ |

## Commands

```bash
cd ml
uv run python -m scripts.download_data   # fetch + verify the dataset
uv run pytest                            # tests (download the data first; the tests do it if missing)
```
