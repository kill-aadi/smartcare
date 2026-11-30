# Walkthrough 05 — AI doctor suggestion

## What was built

- **An `ml/` project** (its own `uv` environment), separate from the backend:
  - `scripts/download_data.py` fetches the Apache-2.0
    [`gretelai/symptom_to_diagnosis`](https://huggingface.co/datasets/gretelai/symptom_to_diagnosis) dataset at a
    pinned revision and refuses the files unless their SHA-256 matches.
  - The dataset has 1,065 English symptom descriptions and 22 diagnoses. `data/disease_to_specialization.csv` maps
    each diagnosis to one of the 12 canonical specialisations, with a reason. 10 are used: there are no ENT or
    gynaecology cases.
  - `smartcare_ml/train.py` fits TF-IDF (single words and pairs) → logistic regression on the 853-row train split
    and scores the 212-row test split it never saw: **accuracy 0.9434, macro-F1 0.9562**. It writes the model
    (250 KB) and `metadata.json` into `backend/ai_suggest/model/`, plus `ml/reports/metrics.json` and a confusion
    matrix.
  - `ml/README.md` is the **model card**. It says plainly that the 94% is on the dataset's own LLM-written style,
    and that short everyday sentences usually score below 0.40.
  - `notebook.ipynb` holds the exploration.
- **`ai_suggest` app in Django:**
  - `predictor.py` loads the model once per process (warmed at start-up) and warns if it was trained with a
    different scikit-learn.
  - `suggest_specializations()` returns the top 3 specialisations with probabilities and `confident` (top ≥ 0.40).
    A missing model file is 503 `model_unavailable`.
  - `ranking.py` ranks the doctors of a specialisation by distance (0.5), soonest free session (0.3) and fee (0.2),
    each normalised across the candidates. Without the patient's location it uses 0.6 and 0.4. Doctors you can't
    book come last.
- **`POST /api/ai/suggest/`** (patients only):
  - The body is symptoms plus an optional location.
  - It returns the suggestions, `confident`, the ranked doctors with distance, next session and score, the
    disclaimer and the model version.
  - Below 0.40 it says **"We're not sure — consider a General Physician."** and lists GPs.
- **ADR 0009** explains why a small, measured classifier replaced the original report's BERT claim, which was never
  built.
- scikit-learn 1.9.1 is pinned in both `ml/` and `backend/`, and a test checks the pins match: the model file is a
  pickle and must be loaded by the same version.

## How one request flows

**The app asks what to do about a skin complaint:** `POST /api/ai/suggest/` with
`{"symptoms": "itchy red scaly patches on my elbows and scalp", "lat": 10.5276, "lng": 76.2144}` and a bearer token.

1. `config/api_urls.py` maps `ai/suggest/` to `ai_suggest.api.SuggestView`. `IsPatient` refuses staff (403); no
   token gets 401.
2. `SuggestRequestSerializer` trims the text:
   - empty or whitespace only → 400
   - over 1000 characters → 400
   - `lat` without `lng` → 400
   - coordinates out of range → 400
3. `predictor.suggest_specializations(text)`:
   1. `get_model()` returns the pipeline loaded at start-up (`functools.cache`, so it's read from disk once per
      process). If the file is missing or can't be read, it raises `ModelUnavailable` → 503.
   2. `predict_proba` scores all 10 specialisations in about 0.2 ms.
   3. It sorts them and keeps the top 3, rounded to 3 dp: Dermatology 0.497, General Physician 0.118,
      Endocrinology 0.065.
   4. `confident = 0.497 ≥ 0.40` → true.
4. The view looks up each suggestion's `specialization_id` in one query and picks the target: the top suggestion if
   confident, otherwise "General Physician".
5. `ranking.rank_doctors(["Dermatology"], lat, lng, now)`:
   1. Candidates are dermatologists that patients can see (active, approved hospital).
   2. One query finds each doctor's first session that hasn't ended and still has a seat.
   3. For each doctor it works out the distance to their hospital, the hours until that session, and its fee.
   4. Each factor is min-max normalised (0 = best). Then `score = 0.5·(1−d) + 0.3·(1−s) + 0.2·(1−f)`.
   5. It sorts bookable doctors first, then by score, then by name.
6. The response (real output from the demo data):

```json
{
  "suggestions": [{"specialization_id": 2, "name": "Dermatology", "probability": 0.497}, …],
  "confident": true,
  "message": null,
  "doctors": [{"id": 104, "name": "Dr Anvi Konda", "specialization": {"id": 2, "name": "Dermatology"},
               "hospital": {"id": 43, "name": "Riverside Demo Hospital"}, "distance_km": 0.0,
               "next_session": {"id": 399, "date": "2026-12-01", "start_time": "09:00:00", "fee": "300.00"},
               "score": 1.0}, …],
  "disclaimer": "Not medical advice. SmartCare suggests which kind of doctor to see; it does not diagnose. In an emergency, contact your local emergency number.",
  "model_version": "1.0.0"
}
```

The same call with `"asdf qwer"` returns `confident: false` (top probability 0.16), the "We're not sure" message and
the General Physicians.

## The files that matter

- `ml/smartcare_ml/train.py`: the whole model: pipeline, held-out evaluation and the files it writes.
- `ml/README.md`: the model card: dataset, licence, mapping, real numbers, confusion matrix, limitations.
- `backend/ai_suggest/predictor.py`: loading the model and turning probabilities into suggestions and `confident`.
- `backend/ai_suggest/ranking.py`: the explainable ranking formula, documented at the top of the file.
- `backend/ai_suggest/api.py`: the endpoint, the exact disclaimer and message strings, and the GP fallback.

## Likely interview questions

**Your report said BERT with 92%. What's the real model and how good is it?**
The BERT model was never built, so the rebuild doesn't claim it (ADR 0009). It's TF-IDF + logistic regression, and
on the dataset's 212 held-out descriptions it gets 94.3% accuracy and 0.956 macro-F1. I'm careful with that
number: the descriptions were rewritten by an LLM into long, regular sentences, so it describes text like that. A
short sentence like "dry cough and fever for three days" only gets Pulmonology at 0.23, which the app treats as
"not sure".

**Why not use BERT or an LLM API now?**
With 1,065 rows, a fine-tuned transformer is hard to show is better, and it's hundreds of MB to ship. An LLM API
would send health text to a third party and cost money per request. The classifier is 250 KB, loads once, answers
in about 0.2 ms, and its probabilities are easy to threshold. `suggest_specializations()` is the seam where a
better model would plug in.

**What stops it from giving dangerous advice?**
It never diagnoses: it only picks a kind of doctor, from a fixed list of 12. Every response carries the "Not
medical advice … emergency number" disclaimer. Below 0.40 it says it isn't sure and suggests a General Physician,
the safest default. Gibberish ("asdf qwer") gets exactly that, and there's a test for it.

**How did you choose the 0.40 threshold?**
It's from the design. With 10 classes, a uniform guess is 0.10, so 0.40 means the model strongly prefers one
answer. The probes in the model card show what it does in practice: clear, dataset-like descriptions pass, and
short or vague ones fall back to a GP. Raising it would send more people to a GP; lowering it would show more
confident-looking wrong answers.

**How are doctors ranked, and why not with ML?**
A weighted sum anyone can check: distance 0.5, how soon the next free session starts 0.3, fee 0.2. Each factor is
scaled to 0–1 across the candidates, so km, hours and rupees can be added. Without location the weights become 0.6
and 0.4. The response includes the distance, the next session and the score, so the app can say why a doctor is
first. Doctors with no bookable session are still shown, but after everyone you can book; a test found that the
plain formula didn't guarantee that.

**How do you know the deployed model is the one you evaluated?**
The dataset is pinned to one revision and checked by SHA-256. Training writes `metadata.json` with the
scikit-learn version, dataset, labels and test scores next to the model. Django warns at load time if the installed
scikit-learn differs, and a test fails if `ml/` and `backend/` pin different versions.

**What did the end-of-milestone review find?**
No critical or important bugs. The reviewer recomputed every number in the model card from the shipped model, and
the empty / too long / gibberish rules held. I still fixed four things. A damaged model file used to stop Django
from starting at all, `migrate` included; now it logs a warning and the API answers 503. A backend test now
catches scikit-learn version drift, which only the CI-less `ml/` tests checked before. And two sentences in the
model card were stronger than the data: "most mistakes are GP ↔ Dermatology" is really 4 of 12, and the test
split has 1 duplicate and 9 near-duplicates of training sentences. Without the near-duplicates the accuracy is
94.58%, so the headline holds, but the card now says all of this.

**Is loading a pickle safe?**
Only because the file comes from this repository: `joblib.load` can run code, so the path comes from settings, never
from a request, and only artefacts built by `ml/` are committed. ADR 0009 says so.
