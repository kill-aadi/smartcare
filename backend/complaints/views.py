"""Staff file complaints from their dashboard; the admin reads them all and replies."""

from django.contrib import messages
from django.db.models import F
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from django.views.generic import FormView, ListView

from accounts.models import Role
from complaints.forms import ComplaintForm, ReplyForm
from complaints.models import Complaint
from complaints.services import file_complaint, reply_to_complaint
from core.exceptions import DomainError
from dashboards.mixins import RoleRequiredMixin


class StaffComplaintsView(RoleRequiredMixin, FormView):
    """Own complaints plus the form. Open to pending/rejected hospitals too: they may need help."""

    allowed_roles = (Role.HOSPITAL, Role.DOCTOR, Role.PHARMACY)
    template_name = "dashboards/complaints/list.html"
    form_class = ComplaintForm

    def get_context_data(self, **kwargs):
        kwargs["complaints"] = self.request.user.complaints.all()
        kwargs["nav_template"] = f"dashboards/{self.request.user.role}/_nav.html"
        return super().get_context_data(**kwargs)

    def form_valid(self, form):
        try:
            file_complaint(self.request.user, form.cleaned_data["message"])
        except DomainError as error:
            form.add_error("message", str(error))
            return self.form_invalid(form)
        messages.success(self.request, "Sent to the SmartCare admin. The reply will appear here.")
        return redirect("dashboards:complaints")


class AdminComplaintListView(RoleRequiredMixin, ListView):
    allowed_roles = (Role.ADMIN,)
    template_name = "dashboards/admin/complaints.html"
    context_object_name = "complaints"

    def get_queryset(self):
        # Unreplied first (oldest waiting longest at the top), then answered, newest first.
        return Complaint.objects.select_related("sender").order_by(
            F("replied_at").desc(nulls_first=True), "created_at"
        )

    def get_context_data(self, **kwargs):
        kwargs["reply_form"] = ReplyForm()
        return super().get_context_data(**kwargs)


class AdminReplyView(RoleRequiredMixin, View):
    allowed_roles = (Role.ADMIN,)

    def post(self, request, pk):
        complaint = get_object_or_404(Complaint, pk=pk)
        try:
            reply_to_complaint(request.user, complaint, request.POST.get("reply", ""))
        except DomainError as error:
            messages.error(request, str(error))
        else:
            messages.success(request, "Reply sent; the sender was emailed.")
        return redirect("dashboards:admin-complaints")
