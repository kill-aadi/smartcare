# SmartCare ML: symptom → specialisation

This folder trains the small classifier behind SmartCare's "which kind of doctor should I see?" suggestion. It is
its own Python project (`uv`), separate from the Django backend, which only loads the finished model file.

> **Not medical advice.** SmartCare suggests which kind of doctor to see; it does not diagnose. In an emergency,
> contact your local emergency number.

## Model card

| | |
|---|---|
| Task | Free-text symptoms (English) → one of 10 specialisations, with a probability for each |
| Model | scikit-learn 1.9.1 `Pipeline`: `TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)` → `LogisticRegression(max_iter=2000, class_weight="balanced")` |
| Version | `1.0.0`, artefact `backend/ai_suggest/model/specialization_clf.joblib` (+ `metadata.json`) |
| Training data | 853 rows (dataset train split) |
| Evaluation data | 212 rows (the dataset's own test split; 1 is also in the train split, see limitations) |
| **Test accuracy** | **0.9434** (200 / 212) |
| **Test macro-F1** | **0.9562** |
| Used by | `POST /api/ai/suggest/`; below 0.40 top probability the app says "We're not sure — consider a General Physician." |

Numbers are exactly what `uv run python -m smartcare_ml.train` printed; they're also in
[`reports/metrics.json`](reports/metrics.json) with per-class precision and recall.

![Confusion matrix on the held-out test set](reports/confusion_matrix.png)

| Specialisation | Precision | Recall | F1 | Test rows |
|---|---|---|---|---|
| Cardiology | 1.000 | 1.000 | 1.000 | 10 |
| Dermatology | 0.897 | 0.946 | 0.921 | 37 |
| Endocrinology | 1.000 | 0.900 | 0.947 | 10 |
| Gastroenterology | 0.926 | 0.926 | 0.926 | 27 |
| General Physician | 0.946 | 0.898 | 0.922 | 59 |
| General Surgery | 1.000 | 1.000 | 1.000 | 10 |
| Neurology | 1.000 | 0.900 | 0.947 | 10 |
| Orthopaedics | 0.952 | 1.000 | 0.976 | 20 |
| Pulmonology | 0.952 | 1.000 | 0.976 | 20 |
| Urology | 0.900 | 1.000 | 0.947 | 9 |

The 12 mistakes: 4 between General Physician and Dermatology (chicken pox and allergies, mapped to General
Physician, are described with rashes too), 3 between General Physician and Gastroenterology, and 5 one-offs.

### Limitations (read these before quoting the accuracy)

- **The 94% is on text written in the same style as the training data.** The dataset's descriptions were rewritten
  by an LLM into long, regular sentences. Short everyday sentences are much harder, and the model says so with low
  probabilities:

  | Sentence | Top suggestion |
  |---|---|
  | "itchy red scaly patches on my elbows and scalp" | Dermatology 0.50 |
  | "dry cough and fever for three days" | Pulmonology 0.23 |
  | "my chest hurts when I climb stairs" | Pulmonology 0.16 (a cardiologist would be the better answer) |
  | "headache" | General Physician 0.36 |
  | "asdf qwer zxcv" | Dermatology 0.16 |

  Everything below 0.40 falls back to "consider a General Physician", so in practice short or vague input sends
  people to a GP. That's the safe default, and it's why the threshold exists.
- **The dataset's own split isn't perfectly clean:** 1 test sentence also appears in the train split, and 9 more
  are near-copies of a training sentence (TF-IDF cosine similarity above 0.9). Without those 9, accuracy is
  0.9458 (192 / 203), so they don't inflate the headline number, but the test set isn't fully independent.
- **Small:** 1,065 rows covering 22 conditions. Anything outside them (eye problems, pregnancy, mental health,
  injuries) gets a guess from the nearest condition it knows.
- **10 of 12 specialisations:** the dataset has no ENT or gynaecology cases, so those are never suggested.
- **English only**, and spelling mistakes hurt (it matches words, it doesn't understand them).
- **Not medical advice.** It suggests which kind of doctor to see; it never diagnoses, and the app always shows the
  disclaimer.

### Why not BERT?

The original 2025–26 report claimed a BERT model with 92% accuracy, but that model was never built. A TF-IDF +
logistic-regression pipeline trains in seconds on a laptop, is a 250 KB file the Django container loads at start-up,
and its probabilities are easy to threshold and explain. See ADR 0009 (added with the suggestion API).

### Retrain

```bash
cd ml
uv run python -m scripts.download_data
uv run python -m smartcare_ml.train --out ../backend/ai_suggest/model
```

This overwrites the artefact, `metadata.json`, `reports/metrics.json` and `reports/confusion_matrix.png`. Update
the numbers above from the printed output, and keep scikit-learn at the same version in `ml/` and `backend/` (the
model file is a pickle).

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
uv run pytest                            # tests (they download the data if it's missing)
uv run python -m smartcare_ml.train --out ../backend/ai_suggest/model
```
