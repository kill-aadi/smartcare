"""Patient API: forward a prescription to a pharmacy, follow the request, pay (simulated)."""

from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.generics import GenericAPIView, ListAPIView, RetrieveAPIView
from rest_framework.response import Response

from bookings.serializers import PaymentSerializer
from core.permissions import IsPatient
from payments.services import pay_pharmacy_request
from pharmacy.models import Pharmacy, PharmacyRequest
from pharmacy.services import forward_prescription
from prescriptions.models import Prescription


class _PharmacyContactSerializer(serializers.ModelSerializer):
    class Meta:
        model = Pharmacy
        fields = ["id", "name", "phone"]


class PharmacyRequestSerializer(serializers.ModelSerializer):
    prescription_id = serializers.IntegerField()
    pharmacy = _PharmacyContactSerializer()

    class Meta:
        model = PharmacyRequest
        fields = [
            "id",
            "prescription_id",
            "pharmacy",
            "status",
            "amount",
            "created_at",
            "responded_at",
            "paid_at",
            "collected_at",
        ]


class ForwardSerializer(serializers.Serializer):
    prescription = serializers.IntegerField(min_value=1)
    pharmacy = serializers.IntegerField(min_value=1)


class _OwnRequestMixin:
    """Filtered by the patient, so other people's requests are 404."""

    permission_classes = [IsPatient]
    serializer_class = PharmacyRequestSerializer

    def get_queryset(self):
        return PharmacyRequest.objects.filter(
            prescription__booking__patient=self.request.user
        ).select_related("pharmacy")


class PharmacyRequestListCreateView(_OwnRequestMixin, ListAPIView):
    @extend_schema(request=ForwardSerializer, responses={201: PharmacyRequestSerializer})
    def post(self, request):
        data = ForwardSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        prescription = get_object_or_404(
            Prescription.objects.filter(booking__patient=request.user),
            pk=data.validated_data["prescription"],
        )
        pharmacy = get_object_or_404(Pharmacy, pk=data.validated_data["pharmacy"])
        req = forward_prescription(request.user, prescription, pharmacy)
        return Response(self.get_serializer(req).data, status=status.HTTP_201_CREATED)


class PharmacyRequestDetailView(_OwnRequestMixin, RetrieveAPIView):
    pass


class PharmacyRequestPayView(_OwnRequestMixin, GenericAPIView):
    serializer_class = PaymentSerializer

    @extend_schema(
        request=None,
        responses=PaymentSerializer,
        description="Simulated payment: no money moves (ADR 0008).",
    )
    def post(self, request, pk):
        req = get_object_or_404(self.get_queryset(), pk=pk)
        return Response(PaymentSerializer(pay_pharmacy_request(request.user, req)).data)
