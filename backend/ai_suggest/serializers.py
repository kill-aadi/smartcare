from rest_framework import serializers

from ai_suggest.predictor import MAX_SYMPTOM_CHARS


class SuggestRequestSerializer(serializers.Serializer):
    symptoms = serializers.CharField(max_length=MAX_SYMPTOM_CHARS)  # trimmed; blank -> 400
    lat = serializers.FloatField(min_value=-90, max_value=90, required=False)
    lng = serializers.FloatField(min_value=-180, max_value=180, required=False)

    def validate(self, data):
        if ("lat" in data) != ("lng" in data):
            raise serializers.ValidationError("Send both lat and lng, or neither.")
        return data


class _SuggestionSerializer(serializers.Serializer):
    specialization_id = serializers.IntegerField(allow_null=True)
    name = serializers.CharField()
    probability = serializers.FloatField()


class _RefSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()


class _NextSessionSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    date = serializers.DateField()
    start_time = serializers.TimeField()
    fee = serializers.DecimalField(max_digits=8, decimal_places=2)


class _RankedDoctorSerializer(serializers.Serializer):
    id = serializers.IntegerField(source="doctor.pk")
    name = serializers.CharField(source="doctor.name")
    specialization = _RefSerializer(source="doctor.specialization")
    hospital = _RefSerializer(source="doctor.hospital")
    distance_km = serializers.FloatField(allow_null=True)
    next_session = _NextSessionSerializer(allow_null=True)
    score = serializers.FloatField()


class SuggestResponseSerializer(serializers.Serializer):
    suggestions = _SuggestionSerializer(many=True)
    confident = serializers.BooleanField()
    message = serializers.CharField(allow_null=True)
    doctors = _RankedDoctorSerializer(many=True)
    disclaimer = serializers.CharField()
    model_version = serializers.CharField()
