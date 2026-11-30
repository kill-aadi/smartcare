"""Everything under /api/: the REST API used by the patient app."""

from django.urls import include, path

from ai_suggest import api as ai_api
from bookings import api as bookings_api
from complaints import api as complaints_api
from doctors import api as doctors_api
from hospitals import api as hospitals_api
from pharmacy import api as pharmacy_api
from prescriptions import api as prescriptions_api

urlpatterns = [
    path("", include("accounts.urls")),
    path("specializations/", doctors_api.SpecializationListView.as_view()),
    path("doctors/", doctors_api.DoctorListView.as_view()),
    path("doctors/<int:pk>/sessions/", bookings_api.DoctorSessionListView.as_view()),
    path("hospitals/", hospitals_api.HospitalListView.as_view()),
    path("hospitals/<int:pk>/", hospitals_api.HospitalDetailView.as_view()),
    path("hospitals/<int:pk>/pharmacies/", hospitals_api.HospitalPharmacyListView.as_view()),
    path("bookings/", bookings_api.BookingListCreateView.as_view()),
    path("bookings/<int:pk>/", bookings_api.BookingDetailView.as_view()),
    path("bookings/<int:pk>/cancel/", bookings_api.BookingCancelView.as_view()),
    path("bookings/<int:pk>/pay/", bookings_api.BookingPayView.as_view()),
    path("bookings/<int:pk>/queue/", bookings_api.BookingQueueView.as_view()),
    path("prescriptions/", prescriptions_api.PrescriptionListView.as_view()),
    path("prescriptions/<int:pk>/", prescriptions_api.PrescriptionDetailView.as_view()),
    path("pharmacy-requests/", pharmacy_api.PharmacyRequestListCreateView.as_view()),
    path("pharmacy-requests/<int:pk>/", pharmacy_api.PharmacyRequestDetailView.as_view()),
    path("pharmacy-requests/<int:pk>/pay/", pharmacy_api.PharmacyRequestPayView.as_view()),
    path("complaints/", complaints_api.ComplaintListCreateView.as_view()),
    path("ai/suggest/", ai_api.SuggestView.as_view()),
]
