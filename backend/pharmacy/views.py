"""Hospital pages for managing its pharmacies, and the pharmacy's own inbox of requests."""

from django.contrib import messages
from django.db.models import Case, When
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from django.views.generic import DetailView, FormView, ListView

from accounts.models import Role
from core.exceptions import DomainError
from dashboards.mixins import ApprovedHospitalRequiredMixin, RoleRequiredMixin
from pharmacy.forms import AcceptRequestForm, PharmacyCreateForm
from pharmacy.models import RequestStatus
from pharmacy.services import (
    InvalidAmount,
    accept_request,
    create_pharmacy,
    mark_collected,
    mark_paid_at_counter,
    reject_request,
)


class HospitalPharmacyListView(ApprovedHospitalRequiredMixin, ListView):
    template_name = "dashboards/hospital/pharmacies.html"
    context_object_name = "pharmacies"

    def get_queryset(self):
        return self.hospital.pharmacies.all()


class HospitalPharmacyCreateView(ApprovedHospitalRequiredMixin, FormView):
    template_name = "dashboards/hospital/pharmacy_form.html"
    form_class = PharmacyCreateForm

    def form_valid(self, form):
        data = form.cleaned_data
        pharmacy = create_pharmacy(
            self.hospital,
            email=data["email"],
            password=data["password1"],
            name=data["name"],
            phone=data["phone"],
        )
        messages.success(self.request, f"{pharmacy.name} added.")
        return redirect("dashboards:hospital-pharmacies")


# ---- Pharmacy: inbox of forwarded prescriptions ------------------------------------------------


class PharmacyRequiredMixin(RoleRequiredMixin):
    allowed_roles = (Role.PHARMACY,)

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and request.user.role == Role.PHARMACY:
            self.pharmacy = request.user.pharmacy
        return super().dispatch(request, *args, **kwargs)

    def own_requests(self):
        """Only this pharmacy's requests: another pharmacy's pk is a 404."""
        return self.pharmacy.requests.select_related(
            "prescription__booking__patient__patient_profile",
            "prescription__booking__session__doctor",
        )


# Work still to do first: pending, then accepted (awaiting payment), then paid (to hand over).
INBOX_ORDER = Case(
    When(status=RequestStatus.PENDING, then=0),
    When(status=RequestStatus.ACCEPTED, then=1),
    When(status=RequestStatus.PAID, collected_at__isnull=True, then=2),
    default=3,
)


class PharmacyInboxView(PharmacyRequiredMixin, ListView):
    template_name = "dashboards/pharmacy/home.html"
    context_object_name = "requests"

    def get_queryset(self):
        return self.own_requests().order_by(INBOX_ORDER, "-created_at")


class PharmacyRequestDetailView(PharmacyRequiredMixin, DetailView):
    template_name = "dashboards/pharmacy/request_detail.html"
    context_object_name = "req"

    def get_queryset(self):
        return self.own_requests().prefetch_related("prescription__items")

    def get_context_data(self, **kwargs):
        kwargs.setdefault("accept_form", AcceptRequestForm())
        return super().get_context_data(**kwargs)


class PharmacyRequestActionView(PharmacyRequiredMixin, View):
    """POST-only: accept (with a price), reject, paid at the counter, collected."""

    action: str = ""
    done_message = {
        "accept": "Accepted. The patient can now pay in the app or at the counter.",
        "reject": "Rejected. The patient can send it to another pharmacy.",
        "paid": "Marked paid at the counter.",
        "collected": "Marked collected.",
    }

    def post(self, request, pk):
        req = get_object_or_404(self.own_requests(), pk=pk)
        try:
            if self.action == "accept":
                form = AcceptRequestForm(request.POST)
                if not form.is_valid():
                    raise InvalidAmount(form.errors["amount"][0])
                accept_request(self.pharmacy, req, form.cleaned_data["amount"])
            else:
                action = {
                    "reject": reject_request,
                    "paid": mark_paid_at_counter,
                    "collected": mark_collected,
                }[self.action]
                action(self.pharmacy, req)
        except DomainError as error:
            messages.error(request, str(error))
        else:
            messages.success(request, self.done_message[self.action])
        return redirect("dashboards:pharmacy-request", pk=req.pk)
