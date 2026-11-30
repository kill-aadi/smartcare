from rest_framework import serializers

from bookings.serializers import _DoctorRefSerializer
from hospitals.models import Hospital
from pharmacy.models import Pharmacy, PharmacyRequest
from prescriptions.models import Prescription, PrescriptionItem


class _HospitalNameSerializer(serializers.ModelSerializer):
    class Meta:
        model = Hospital
        fields = ["id", "name"]


class _ItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = PrescriptionItem
        fields = ["medicine", "dosage", "frequency", "duration"]


class _PharmacyRefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Pharmacy
        fields = ["id", "name"]


class _RequestRefSerializer(serializers.ModelSerializer):
    pharmacy = _PharmacyRefSerializer()

    class Meta:
        model = PharmacyRequest
        fields = ["id", "pharmacy", "status", "amount"]


class PrescriptionSerializer(serializers.ModelSerializer):
    booking_id = serializers.IntegerField()
    doctor = _DoctorRefSerializer(source="booking.session.doctor")
    hospital = _HospitalNameSerializer(source="booking.session.doctor.hospital")
    items = _ItemSerializer(many=True)
    requests = _RequestRefSerializer(source="pharmacy_requests", many=True)

    class Meta:
        model = Prescription
        fields = [
            "id",
            "booking_id",
            "created_at",
            "doctor",
            "hospital",
            "symptoms",
            "diagnosis",
            "notes",
            "items",
            "requests",
        ]
