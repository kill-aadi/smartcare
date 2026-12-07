import pytest
from django.urls import reverse

from core.factories import DoctorFactory

pytestmark = pytest.mark.django_db


def test_visitors_see_the_landing_page(client):
    response = client.get(reverse("home"))

    assert response.status_code == 200
    assert "One system, five roles" in response.content.decode()


def test_logged_in_staff_skip_the_landing_page(client):
    client.force_login(DoctorFactory().user)

    response = client.get(reverse("home"))

    assert response.status_code == 302
    assert response.url == reverse("dashboards:root")


def test_login_page_offers_demo_accounts_in_development(client, settings):
    settings.DEBUG = True

    page = client.get(reverse("login")).content.decode()

    assert "Demo accounts" in page
    assert "doctor@smartcare.test" in page


def test_login_page_never_offers_demo_accounts_in_production(client, settings):
    settings.DEBUG = False

    page = client.get(reverse("login")).content.decode()

    assert "Demo accounts" not in page
    assert "demo-pass-123" not in page
