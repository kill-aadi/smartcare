# 0009. A small TF-IDF classifier instead of the report's BERT claim

- **Status:** Accepted
- **Date:** 2026-11-30

## Context
The original final-year report said SmartCare used a BERT model that suggested a specialist with 92% accuracy.
That model was never built, and the claim can't be reproduced. The rebuild needs a suggestion feature that is
real, measured on held-out data, small enough to ship inside the Django container, and honest about its limits.
It must never look like a diagnosis.

## Decision
- Train a scikit-learn pipeline in `ml/`: `TfidfVectorizer` (1–2 grams) → `LogisticRegression`
  (`class_weight="balanced"`), on the Apache-2.0 `gretelai/symptom_to_diagnosis` dataset (1,065 English
  descriptions, 22 diagnoses). Each diagnosis is mapped to one of the 12 canonical specialisations.
- Report the real held-out numbers in the model card (`ml/README.md`): accuracy **0.9434**, macro-F1 **0.9562**
  on the dataset's 212-row test split, plus the confusion matrix and the limitations.
- Ship the 250 KB `joblib` artefact with the backend, pin the same scikit-learn version in `ml/` and `backend/`,
  and load it once per process.
- If the top probability is below **0.40**, say "We're not sure — consider a General Physician." and list GPs.
  Every response and screen carries the "Not medical advice" disclaimer.
- Rank doctors with a transparent weighted formula (distance, soonest free session, fee) rather than a model, so
  the order can be explained.

## Consequences
- Trains in seconds; in the backend container a prediction takes about 0.2 ms, and loading the model (including
  importing scikit-learn) about a second, once at start-up. No GPU or external AI service, no patient text leaves
  the server, and the tests run the real model.
- Short, everyday sentences often score below 0.40 and fall back to a GP. That's deliberate and safe, but it means
  the headline 94% only describes text written like the dataset. The model card says so.
- No ENT or gynaecology suggestions: the dataset has no such cases.
- The model file is a pickle: only load artefacts built by this repo's `ml/` project.

## Alternatives considered
- **Fine-tuned BERT / DistilBERT:** likely better on varied wording, but hundreds of MB, slower start-up, a GPU or
  long CPU training run, and on 1,065 rows the gain is hard to demonstrate honestly.
- **An LLM API (e.g. "which specialist for these symptoms?"):** flexible, but sends health text to a third party,
  costs per request, needs keys and is hard to evaluate or bound. Possible as a v2 experiment behind the same
  `suggest_specializations()` seam.
- **Keyword rules:** easy to explain, but brittle and impossible to measure fairly.
