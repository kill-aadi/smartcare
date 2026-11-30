"""Doctor writes a prescription for one of their bookings."""

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View

from bookings.models import Booking
from bookings.views import DoctorRequiredMixin
from core.exceptions import DomainError
from prescriptions.forms import ITEMS_PREFIX, PrescriptionForm, PrescriptionItemFormSet
from prescriptions.services import write_prescription

MAX_ROW = 50


class PrescribeView(DoctorRequiredMixin, View):
    template_name = "dashboards/doctor/prescription_form.html"

    def get_booking(self, pk):
        bookings = Booking.objects.filter(session__doctor=self.doctor)  # others' -> 404
        return get_object_or_404(
            bookings.select_related("session", "patient__patient_profile"), pk=pk
        )

    def render_form(self, booking, form, formset):
        context = {"booking": booking, "form": form, "formset": formset}
        return render(self.request, self.template_name, context)

    def get(self, request, pk):
        booking = self.get_booking(pk)
        form = PrescriptionForm(initial={"symptoms": booking.description})
        return self.render_form(booking, form, PrescriptionItemFormSet(prefix=ITEMS_PREFIX))

    def post(self, request, pk):
        booking = self.get_booking(pk)
        form = PrescriptionForm(request.POST)
        formset = PrescriptionItemFormSet(request.POST, prefix=ITEMS_PREFIX)
        if form.is_valid() and formset.is_valid():
            items = [row for row in formset.cleaned_data if row]
            try:
                write_prescription(self.doctor, booking, items=items, **form.cleaned_data)
            except DomainError as error:
                form.add_error(None, str(error))
            else:
                messages.success(
                    request, f"Prescription saved; token {booking.token_no} completed."
                )
                return redirect("dashboards:doctor-today")
        return self.render_form(booking, form, formset)


class ItemRowView(DoctorRequiredMixin, View):
    """HTMX "Add medicine": one more blank row, and the formset's TOTAL_FORMS bumped out of band."""

    def get(self, request, pk):
        try:
            n = min(max(int(request.GET.get("n", "1")), 0), MAX_ROW)
        except ValueError:
            n = 1
        formset = PrescriptionItemFormSet(prefix=ITEMS_PREFIX)
        row = formset.form(
            prefix=f"{ITEMS_PREFIX}-{n}", empty_permitted=True, use_required_attribute=False
        )
        context = {"item": row, "next_n": n + 1, "booking_pk": pk, "prefix": ITEMS_PREFIX}
        return render(request, "dashboards/doctor/_prescription_item_row.html", context)
