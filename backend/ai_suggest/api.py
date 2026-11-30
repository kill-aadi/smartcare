"""POST /api/ai/suggest/: symptoms in, suggested specialisations and ranked doctors out."""

from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from ai_suggest.predictor import suggest_specializations
from ai_suggest.ranking import rank_doctors
from ai_suggest.serializers import SuggestRequestSerializer, SuggestResponseSerializer
from core.permissions import IsPatient
from doctors.models import Specialization

DISCLAIMER = (
    "Not medical advice. SmartCare suggests which kind of doctor to see; it does not diagnose. "
    "In an emergency, contact your local emergency number."
)
LOW_CONFIDENCE_MESSAGE = "We're not sure — consider a General Physician."
FALLBACK_SPECIALIZATION = "General Physician"


class SuggestView(APIView):
    permission_classes = [IsPatient]

    @extend_schema(
        request=SuggestRequestSerializer,
        responses=SuggestResponseSerializer,
        description=(
            "Suggests which kind of doctor to see and ranks matching doctors (distance 0.5, "
            "soonest free session 0.3, fee 0.2; without lat/lng: 0.6 / 0.4). " + DISCLAIMER
        ),
    )
    def post(self, request):
        data = SuggestRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        result = suggest_specializations(data.validated_data["symptoms"])

        ids = dict(
            Specialization.objects.filter(
                name__in=[s.name for s in result.suggestions]
            ).values_list("name", "pk")
        )
        target = result.suggestions[0].name if result.confident else FALLBACK_SPECIALIZATION
        doctors = rank_doctors(
            [target],
            lat=data.validated_data.get("lat"),
            lng=data.validated_data.get("lng"),
            now=timezone.now(),
        )
        body = {
            "suggestions": [
                {"specialization_id": ids.get(s.name), "name": s.name, "probability": s.probability}
                for s in result.suggestions
            ],
            "confident": result.confident,
            "message": None if result.confident else LOW_CONFIDENCE_MESSAGE,
            "doctors": doctors,
            "disclaimer": DISCLAIMER,
            "model_version": result.model_version,
        }
        return Response(SuggestResponseSerializer(body).data)
