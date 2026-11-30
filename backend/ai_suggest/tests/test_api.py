import datetime as dt
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from ai_suggest.predictor import get_model
from core.factories import DoctorFactory, PatientFactory, SessionFactory, SpecializationFactory

URL = "/api/ai/suggest/"
DISCLAIMER = (
    "Not medical advice. SmartCare suggests which kind of doctor to see; it does not diagnose. "
    "In an emergency, contact your local emergency number."
)
LOW_CONFIDENCE = "We're not sure — consider a General Physician."
SKIN = "itchy red scaly patches on my elbows and scalp"


@pytest.fixture
def api(db):
    client = APIClient()
    client.force_authenticate(PatientFactory())
    return client


@pytest.fixture
def doctors(db):
    gp = SpecializationFactory(name="General Physician")
    derm = SpecializationFactory(name="Dermatology")
    tomorrow = timezone.localdate() + dt.timedelta(days=1)
    made = {}
    for name, spec in [("Dr Gp", gp), ("Dr Derm", derm), ("Dr Derm Two", derm)]:
        doctor = DoctorFactory(name=name, specialization=spec)
        SessionFactory(doctor=doctor, date=tomorrow, fee=Decimal("250"))
        made[name] = doctor
    return made


@pytest.mark.parametrize("symptoms", ["", "   ", "\n\t"])
def test_empty_symptoms_are_400(api, symptoms):
    assert api.post(URL, {"symptoms": symptoms}).status_code == 400


def test_missing_symptoms_is_400(api):
    assert api.post(URL, {}).status_code == 400


def test_more_than_1000_characters_is_400(api):
    assert api.post(URL, {"symptoms": "a" * 1001}).status_code == 400
    assert api.post(URL, {"symptoms": "cough " * 166}).status_code == 200  # 996 chars


def test_gibberish_is_not_confident_and_suggests_a_gp(api, doctors):
    response = api.post(URL, {"symptoms": "asdf qwer"})

    body = response.json()
    assert response.status_code == 200
    assert body["confident"] is False
    assert body["message"] == LOW_CONFIDENCE
    assert [d["name"] for d in body["doctors"]] == ["Dr Gp"]
    assert body["disclaimer"] == DISCLAIMER


def test_a_skin_complaint_lists_dermatologists(api, doctors):
    response = api.post(URL, {"symptoms": SKIN, "lat": 10.52, "lng": 76.21}, format="json")

    body = response.json()
    assert body["confident"] is True
    assert body["message"] is None
    assert body["suggestions"][0]["name"] == "Dermatology"
    assert body["suggestions"][0]["specialization_id"] == doctors["Dr Derm"].specialization_id
    assert {d["name"] for d in body["doctors"]} == {"Dr Derm", "Dr Derm Two"}
    doctor = body["doctors"][0]
    assert doctor["specialization"] == {
        "id": doctors["Dr Derm"].specialization_id,
        "name": "Dermatology",
    }
    assert set(doctor["hospital"]) == {"id", "name"}
    assert isinstance(doctor["distance_km"], float)
    assert set(doctor["next_session"]) == {"id", "date", "start_time", "fee"}
    assert 0 <= doctor["score"] <= 1
    assert body["disclaimer"] == DISCLAIMER
    assert body["model_version"] == "1.0.0"


def test_without_a_location_distance_is_null(api, doctors):
    body = api.post(URL, {"symptoms": SKIN}).json()

    assert all(d["distance_km"] is None for d in body["doctors"])


def test_latitude_without_longitude_is_400(api):
    assert api.post(URL, {"symptoms": SKIN, "lat": 10.5}).status_code == 400


def test_out_of_range_coordinates_are_400(api):
    assert api.post(URL, {"symptoms": SKIN, "lat": 91, "lng": 0}).status_code == 400


def test_unauthenticated_is_401(db):
    assert APIClient().post(URL, {"symptoms": SKIN}).status_code == 401


def test_staff_are_403(db):
    client = APIClient()
    client.force_authenticate(DoctorFactory().user)

    assert client.post(URL, {"symptoms": SKIN}).status_code == 403


def test_missing_model_is_503(api, settings, tmp_path):
    settings.AI_MODEL_PATH = tmp_path / "missing.joblib"
    get_model.cache_clear()
    try:
        response = api.post(URL, {"symptoms": SKIN})
    finally:
        get_model.cache_clear()

    assert response.status_code == 503
    assert response.json()["code"] == "model_unavailable"
