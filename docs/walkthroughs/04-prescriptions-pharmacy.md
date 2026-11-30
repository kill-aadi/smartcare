# Walkthrough 04 — Prescriptions, pharmacy requests, complaints and admin stats

## What was built

- **Prescriptions** (`prescriptions` app):
  - A `Prescription` belongs to exactly one booking (1:1). It has symptoms, a diagnosis, optional notes and one or
    more `PrescriptionItem`s: medicine, dosage, how often, for how long.
  - The doctor writes it at `/dashboard/doctor/bookings/<id>/prescribe/`. The **Today** queue card has a **Write
    prescription** button for the patient being seen.
  - Symptoms are prefilled with what the patient typed when booking.
  - **+ Add medicine** fetches one more blank row over HTMX. Rows left completely empty are skipped.
  - Saving the prescription **completes the booking** in the same transaction. A second prescription for the same
    booking gets 409 `already_prescribed`. Another doctor's booking is a 404 on the page and `NotAllowed` in the
    service. Cancelled, no-show and completed bookings are refused, and so is a token that hasn't been called yet
    (the same rule as **Mark consultation complete**).
- **Pharmacy requests** (`pharmacy` app):
  - The patient forwards a prescription to a pharmacy **at the hospital where they were prescribed**, otherwise
    400 `wrong_hospital`.
  - A `PharmacyRequest` moves `pending → accepted (with a price) → paid → collected`, or `pending → rejected`.
  - Only one request per prescription can be open at a time (pending, accepted or paid). A database constraint
    backs this up. After a rejection the patient can try another pharmacy.
  - The patient pays in the app (simulated, `SIM-…` reference), or the pharmacy clicks **Paid at the counter**
    (recorded with `provider = "counter"`). Then the pharmacy marks the medicines **collected**.
  - The pharmacy dashboard is now an **inbox**, ordered new → awaiting payment → to hand over → done. Each request
    page shows the prescription's medicines and the one next action.
- **Payments:** `Payment` can now pay for a booking *or* a pharmacy request. A `CheckConstraint` makes sure every
  payment row points at exactly one of the two.
- **Patient API:**
  - `GET /api/prescriptions/` and `/<id>/`
  - `POST /api/pharmacy-requests/` (forward)
  - `GET /api/pharmacy-requests/` and `/<id>/`
  - `POST /api/pharmacy-requests/<id>/pay/`
  - `GET/POST /api/complaints/`
- **Complaints** (`complaints` app):
  - Hospitals, doctors and pharmacies file complaints at `/dashboard/complaints/`. That includes a pending or
    rejected hospital: the rejected page links there.
  - Patients file them through the API.
  - The sender's role is saved with the complaint, so it stays right if their role changes later.
  - The admin sees every complaint at `/dashboard/admin/complaints/`, unanswered first, and replies once. The sender
    is emailed (printed to the console in v1).
- **Admin overview:** seven count cards plus a Chart.js bar chart of bookings per day for the last 14 days.
  Cancelled bookings aren't counted, and days with none show 0. Chart.js 4.6.1 is stored in the repo, so the
  dashboard works offline.
- **Demo data:**
  - `patient@` has four past consultations with `doctor@`, each with a prescription at a different stage: rejected,
    paid and collected, priced and waiting for payment, and not sent yet.
  - `pharmacy@` has a new request from another patient.
  - The other doctors have past sessions, so the chart has bars.
  - There are four complaints, two of them answered.

## How one request flows

**A patient forwards a prescription:** `POST /api/pharmacy-requests/` with `{"prescription": 12, "pharmacy": 3}`
and a bearer token.

1. `config/api_urls.py` maps `pharmacy-requests/` to `pharmacy.api.PharmacyRequestListCreateView`.
2. `IsPatient` lets only patients in. A doctor's token gets 403.
3. `ForwardSerializer` checks that both ids are positive integers; anything else → 400.
4. The view looks the prescription up **among this patient's own prescriptions**
   (`Prescription.objects.filter(booking__patient=request.user)`). Someone else's id is a plain 404, so nobody can
   probe which prescription ids exist. A missing pharmacy is also 404.
5. It calls `pharmacy.services.forward_prescription(patient, prescription, pharmacy)`. In one transaction:
   1. `select_for_update()` locks the prescription row. If two taps arrive together, the second waits here.
   2. Not the patient's prescription → `NotAllowed` (a second safety net after step 4).
   3. `pharmacy.hospital_id` must equal the prescribing doctor's hospital → otherwise `WrongHospital` (400).
   4. An open request already exists → `AlreadyForwarded` (409). The second tap from step 1 ends here.
   5. It creates the `PharmacyRequest` with status `pending`.
6. The view returns 201 with `PharmacyRequestSerializer`: id, pharmacy name and phone, status, amount (null until
   priced) and the four timestamps.

**Then the pharmacy prices it:** on `/dashboard/pharmacy/requests/<id>/` it types ₹250 and clicks **Accept**.

1. `PharmacyRequestActionView(action="accept")` looks the request up in `self.pharmacy.requests`, so another
   pharmacy gets 404.
2. `AcceptRequestForm` parses the amount. `accept_request()` locks the request, checks it's still `pending` and that
   the price is above ₹0 (`InvalidAmount`), then sets `accepted`, the amount and `responded_at`.
3. The view redirects back to the request page with a message. Next time the app reads the request it shows
   "₹250 · Pay", and `POST …/pay/` runs `pay_pharmacy_request()`, which works like `pay_booking()` from milestone 3.

## The files that matter

- `backend/prescriptions/services.py`: `write_prescription()`, one transaction that writes the prescription and
  items and completes the booking.
- `backend/pharmacy/services.py`: the whole request lifecycle, from `forward_prescription()` through accept, reject,
  paid at the counter and collected.
- `backend/payments/models.py`: the `payment_has_exactly_one_target` constraint.
- `backend/pharmacy/views.py`: the pharmacy inbox. Every query starts from `self.pharmacy.requests`.
- `backend/dashboards/stats.py`: `system_stats()` and the zero-filled `bookings_per_day()`.

## Likely interview questions

**Why does writing a prescription complete the booking, instead of a separate "complete" click?**
Because they're one event: the consultation ended with this outcome. Doing both in one transaction means there's
never a completed consultation without its prescription, or a prescription on a booking that still says "booked".
The doctor can still use **Mark consultation complete** when no medicine is needed.

**How do you stop a patient sending the same prescription to two pharmacies at once?**
Two layers again. `forward_prescription()` locks the prescription row and checks for an open request, so a double
tap gets 409 `already_forwarded`. A partial unique constraint (`UNIQUE (prescription) WHERE status IN ('pending',
'accepted', 'paid')`) stops a second open request even if some future code forgets the check. Rejected requests
aren't in the condition, so after a rejection the patient can try somewhere else.

**Why must the pharmacy be at the same hospital as the doctor?**
The original design ties pharmacies to hospitals: a patient sends the prescription to the pharmacy downstairs,
not to any shop in the city. It also keeps every request inside one hospital's data. A wider network would be a
product change: drop the check and let the patient pick by distance.

**Why one `Payment` table with two nullable foreign keys instead of two tables?**
Both payments are the same thing: an amount, a payer, a provider and a reference. One table keeps one place for
a real payment gateway to plug in and one list of every payment. The risk with nullable FKs is a row pointing at
both or neither, so a `CheckConstraint` makes the database refuse those. There's a test that tries it and gets an
`IntegrityError`.

**What did the end-of-milestone review find?**
No critical problems, and the "another patient's record is 404" rule held on every new endpoint. It found one real
bug: the prescribe URL accepted any of the doctor's bookings, so a stale tab could prescribe for, and so close, the
booking of a patient still waiting, even one in next week's session. `write_prescription()` now refuses a token
that hasn't been called, exactly like **Mark consultation complete**. It also found that a fast double click on
"+ Add medicine" could make two rows with the same number and silently lose one; `hx-sync="this:drop"` makes the
button ignore the second click while the first is loading. Both fixes have a test that failed first.

**How does the "Add medicine" button work without JavaScript of your own?**
A Django formset numbers its rows (`items-0-medicine`, `items-1-…`) and keeps a hidden `TOTAL_FORMS` count. The
button does `hx-get …/item-row/?n=2`. The server renders row 2 and, using HTMX's out-of-band swap, also replaces
`TOTAL_FORMS` with 3 and the button with one that asks for `n=3` next time. The server stays the only place that
knows how a row looks.

**Why can a rejected hospital still file a complaint?**
It's the only way it can reach the admin: it can't add doctors or do anything else. Filing a complaint doesn't
reveal anything to patients, so the page lets every staff role in, approved or not.

**How is the bookings-per-day chart built, and why zero-fill?**
One `GROUP BY session.date` query counts non-cancelled bookings in the 14-day window. Python then walks the 14
dates and fills the missing ones with 0, because a bar chart with gaps would silently skip quiet days. The data
reaches the page through Django's `json_script`, which escapes it safely, so nothing user-controlled is pasted
into a `<script>` tag.
