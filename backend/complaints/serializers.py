from rest_framework import serializers

from complaints.models import Complaint


class ComplaintSerializer(serializers.ModelSerializer):
    class Meta:
        model = Complaint
        fields = ["id", "message", "reply", "created_at", "replied_at"]
        read_only_fields = ["reply", "created_at", "replied_at"]
