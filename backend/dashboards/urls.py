from django.urls import include, path

from bookings import views as booking_views
from complaints import views as complaint_views
from dashboards import views
from doctors import views as doctor_views
from hospitals.models import ApprovalStatus
from pharmacy import views as pharmacy_views

app_name = "dashboards"

urlpatterns = [
    path("", views.dashboard_root, name="root"),
    path("use-the-app/", views.PatientUseAppView.as_view(), name="patient-use-app"),
    path(
        "pending/",
        views.HospitalStatusView.as_view(
            template_name="dashboards/pending.html", expected_status=ApprovalStatus.PENDING
        ),
        name="pending",
    ),
    path(
        "rejected/",
        views.HospitalStatusView.as_view(
            template_name="dashboards/rejected.html", expected_status=ApprovalStatus.REJECTED
        ),
        name="rejected",
    ),
    path("admin/", views.AdminHomeView.as_view(), name="admin-home"),
    path("admin/hospitals/", views.AdminHospitalListView.as_view(), name="admin-hospitals"),
    path(
        "admin/hospitals/<int:pk>/",
        views.AdminHospitalDetailView.as_view(),
        name="admin-hospital-detail",
    ),
    path(
        "admin/hospitals/<int:pk>/licence/",
        views.AdminLicenceView.as_view(),
        name="admin-hospital-licence",
    ),
    path("admin/users/", views.AdminUserListView.as_view(), name="admin-users"),
    path(
        "admin/complaints/",
        complaint_views.AdminComplaintListView.as_view(),
        name="admin-complaints",
    ),
    path(
        "admin/complaints/<int:pk>/reply/",
        complaint_views.AdminReplyView.as_view(),
        name="admin-complaint-reply",
    ),
    path("complaints/", complaint_views.StaffComplaintsView.as_view(), name="complaints"),
    path("hospital/", views.HospitalHomeView.as_view(), name="hospital-home"),
    path(
        "hospital/doctors/",
        doctor_views.HospitalDoctorListView.as_view(),
        name="hospital-doctors",
    ),
    path(
        "hospital/doctors/new/",
        doctor_views.HospitalDoctorCreateView.as_view(),
        name="hospital-doctor-new",
    ),
    path(
        "hospital/doctors/<int:pk>/",
        doctor_views.HospitalDoctorUpdateView.as_view(),
        name="hospital-doctor-edit",
    ),
    path(
        "hospital/doctors/<int:pk>/active/",
        doctor_views.HospitalDoctorToggleActiveView.as_view(),
        name="hospital-doctor-active",
    ),
    path(
        "hospital/pharmacies/",
        pharmacy_views.HospitalPharmacyListView.as_view(),
        name="hospital-pharmacies",
    ),
    path(
        "hospital/pharmacies/new/",
        pharmacy_views.HospitalPharmacyCreateView.as_view(),
        name="hospital-pharmacy-new",
    ),
    path(
        "hospital/bookings/",
        booking_views.HospitalBookingListView.as_view(),
        name="hospital-bookings",
    ),
    path("doctor/", views.DoctorHomeView.as_view(), name="doctor-home"),
    path("doctor/", include("bookings.urls")),
    path("pharmacy/", pharmacy_views.PharmacyInboxView.as_view(), name="pharmacy-home"),
    path(
        "pharmacy/requests/<int:pk>/",
        pharmacy_views.PharmacyRequestDetailView.as_view(),
        name="pharmacy-request",
    ),
    *[
        path(
            f"pharmacy/requests/<int:pk>/{action}/",
            pharmacy_views.PharmacyRequestActionView.as_view(action=action),
            name=f"pharmacy-request-{action}",
        )
        for action in ("accept", "reject", "paid", "collected")
    ],
]
