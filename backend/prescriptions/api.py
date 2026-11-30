"""Patient API: my prescriptions (read-only; doctors write them on the dashboard)."""

from rest_framework.generics import ListAPIView, RetrieveAPIView

from core.permissions import IsPatient
from prescriptions.models import Prescription
from prescriptions.serializers import PrescriptionSerializer


class _OwnPrescriptionMixin:
    """Filtered by the patient, so other people's prescriptions are 404."""

    permission_classes = [IsPatient]
    serializer_class = PrescriptionSerializer

    def get_queryset(self):
        return (
            Prescription.objects.filter(booking__patient=self.request.user)
            .select_related(
                "booking__session__doctor__specialization", "booking__session__doctor__hospital"
            )
            .prefetch_related("items", "pharmacy_requests__pharmacy")
        )


class PrescriptionListView(_OwnPrescriptionMixin, ListAPIView):
    pass


class PrescriptionDetailView(_OwnPrescriptionMixin, RetrieveAPIView):
    pass
