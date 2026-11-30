import pytest

from bookings.models import BookingStatus
from core.exceptions import InvalidTransition
from core.factories import BookingFactory, SessionFactory
from prescriptions.models import Prescription
from prescriptions.services import write_prescription

ITEM = {
    "medicine": "ORS sachet",
    "dosage": "1 sachet",
    "frequency": "after each stool",
    "duration": "3 days",
}


def test_an_uncalled_patient_cannot_be_prescribed(db):
    session = SessionFactory(current_token=2)
    waiting = BookingFactory(session=session, token_no=5)

    with pytest.raises(InvalidTransition, match="hasn't been called"):
        write_prescription(
            session.doctor,
            waiting,
            symptoms="Loose stools",
            diagnosis="Gastroenteritis",
            items=[ITEM],
        )

    waiting.refresh_from_db()
    assert waiting.status == BookingStatus.BOOKED
    assert not Prescription.objects.exists()


def test_add_medicine_button_ignores_a_second_click_while_loading(db, client):
    session = SessionFactory(current_token=1)
    booking = BookingFactory(session=session, token_no=1)
    client.force_login(session.doctor.user)
    url = f"/dashboard/doctor/bookings/{booking.pk}/prescribe/"

    page = client.get(url).content.decode()
    row = client.get(url + "item-row/?n=1").content.decode()

    for html in (page, row):
        button = html[html.index('id="add-item"') :].split(">", 1)[0]
        assert 'hx-sync="this:drop"' in button
