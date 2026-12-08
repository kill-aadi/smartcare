import pytest
from django.test import Client, override_settings


@pytest.mark.django_db
@override_settings(ALLOWED_HOSTS=["smartcare.example"], APP_VERSION="abc")
def test_healthz_ok_without_db_or_host_check(django_assert_num_queries):
    # Container Apps probes call the replica by its internal IP, not the public host name.
    with django_assert_num_queries(0):
        response = Client().get("/healthz", HTTP_HOST="10.0.0.7:8000")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": "abc"}


@pytest.mark.django_db
@override_settings(ALLOWED_HOSTS=["smartcare.example"])
def test_other_paths_still_check_host():
    response = Client().get("/", HTTP_HOST="10.0.0.7:8000")

    assert response.status_code == 400


@pytest.mark.django_db
@override_settings(ALLOWED_HOSTS=["testserver"])
def test_healthz_rejects_post():
    response = Client().post("/healthz")

    assert not (response.status_code == 200 and response.get("Content-Type") == "application/json")
