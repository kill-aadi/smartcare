import pytest
from rest_framework.test import APIClient

from accounts.models import Role
from complaints.models import Complaint
from complaints.services import AlreadyReplied, EmptyMessage, file_complaint, reply_to_complaint
from core.exceptions import NotAllowed
from core.factories import (
    DoctorFactory,
    HospitalFactory,
    PatientFactory,
    PharmacyFactory,
    UserFactory,
)


@pytest.fixture
def admin_user(db):
    return UserFactory(role=Role.ADMIN)


@pytest.fixture
def complaint(db):
    return file_complaint(DoctorFactory().user, "  The queue page froze twice today.  ")


# ---- services -----------------------------------------------------------------------------------


def test_filing_strips_the_message_and_snapshots_the_role(complaint):
    assert complaint.message == "The queue page froze twice today."
    assert complaint.role == Role.DOCTOR
    assert (complaint.reply, complaint.replied_at) == ("", None)


def test_role_snapshot_survives_a_later_role_change(complaint):
    complaint.sender.role = Role.PATIENT
    complaint.sender.save()

    complaint.refresh_from_db()
    assert complaint.role == Role.DOCTOR


@pytest.mark.parametrize("message", ["", "   \n\t "])
def test_an_empty_message_is_refused(db, message):
    with pytest.raises(EmptyMessage):
        file_complaint(PatientFactory(), message)
    assert not Complaint.objects.exists()


def test_admin_replies_and_the_sender_gets_an_email(admin_user, complaint, mailoutbox):
    reply_to_complaint(admin_user, complaint, "  Fixed in today's update, thanks.  ")

    complaint.refresh_from_db()
    assert complaint.reply == "Fixed in today's update, thanks."
    assert complaint.replied_at is not None
    assert len(mailoutbox) == 1
    assert mailoutbox[0].to == [complaint.sender.email]
    assert "Fixed in today's update" in mailoutbox[0].body


def test_only_an_admin_can_reply(complaint):
    with pytest.raises(NotAllowed):
        reply_to_complaint(PharmacyFactory().user, complaint, "Not me")


def test_an_empty_reply_is_refused(admin_user, complaint):
    with pytest.raises(EmptyMessage):
        reply_to_complaint(admin_user, complaint, "  ")


def test_replying_twice_is_refused(admin_user, complaint):
    reply_to_complaint(admin_user, complaint, "First answer")

    with pytest.raises(AlreadyReplied):
        reply_to_complaint(admin_user, complaint, "Second answer")


# ---- staff dashboards ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "make_user",
    [
        lambda: HospitalFactory().user,
        lambda: DoctorFactory().user,
        lambda: PharmacyFactory().user,
    ],
    ids=["hospital", "doctor", "pharmacy"],
)
def test_each_staff_role_files_from_the_dashboard(db, client, make_user):
    user = make_user()
    client.force_login(user)

    response = client.post("/dashboard/complaints/", {"message": "Please add a print button."})

    assert response.status_code == 302
    complaint = Complaint.objects.get()
    assert (complaint.sender, complaint.role) == (user, user.role)
    assert "Please add a print button." in client.get("/dashboard/complaints/").content.decode()


def test_staff_see_only_their_own_complaints(client, complaint):
    client.force_login(PharmacyFactory().user)

    assert complaint.message not in client.get("/dashboard/complaints/").content.decode()


def test_whitespace_complaint_shows_an_error(db, client):
    client.force_login(DoctorFactory().user)

    response = client.post("/dashboard/complaints/", {"message": "   "})

    assert response.status_code == 200
    assert not Complaint.objects.exists()


def test_admin_page_lists_unreplied_first_and_replies(admin_user, client, complaint):
    answered = file_complaint(PatientFactory(), "Old issue")
    reply_to_complaint(admin_user, answered, "Done")
    client.force_login(admin_user)

    html = client.get("/dashboard/admin/complaints/").content.decode()
    assert html.index(complaint.message) < html.index("Old issue")

    response = client.post(
        f"/dashboard/admin/complaints/{complaint.pk}/reply/", {"reply": "Looking into it."}
    )
    assert response.status_code == 302
    complaint.refresh_from_db()
    assert complaint.reply == "Looking into it."


def test_non_admin_cannot_open_the_admin_complaints_page(client, complaint):
    client.force_login(complaint.sender)

    assert client.get("/dashboard/admin/complaints/").status_code == 403


# ---- patient API --------------------------------------------------------------------------------


def _api(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def test_patient_files_and_lists_only_their_own(db, complaint):
    patient = PatientFactory()
    api = _api(patient)

    response = api.post("/api/complaints/", {"message": "Booking screen is slow."})

    assert response.status_code == 201
    body = response.json()
    assert (body["message"], body["reply"], body["replied_at"]) == (
        "Booking screen is slow.",
        "",
        None,
    )
    assert [row["message"] for row in api.get("/api/complaints/").json()] == [
        "Booking screen is slow."
    ]


def test_patient_api_empty_message_is_400(db):
    response = _api(PatientFactory()).post("/api/complaints/", {"message": "  "})

    assert response.status_code == 400
