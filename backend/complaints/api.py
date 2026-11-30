"""Patient API: file a complaint and read the admin's replies."""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.generics import ListAPIView
from rest_framework.response import Response

from complaints.serializers import ComplaintSerializer
from complaints.services import file_complaint
from core.permissions import IsPatient


class ComplaintListCreateView(ListAPIView):
    permission_classes = [IsPatient]
    serializer_class = ComplaintSerializer

    def get_queryset(self):
        return self.request.user.complaints.all()

    @extend_schema(request=ComplaintSerializer, responses={201: ComplaintSerializer})
    def post(self, request):
        data = self.get_serializer(data=request.data)
        data.is_valid(raise_exception=True)
        complaint = file_complaint(request.user, data.validated_data["message"])
        return Response(self.get_serializer(complaint).data, status=status.HTTP_201_CREATED)
