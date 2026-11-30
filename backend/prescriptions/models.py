from django.db import models


class Prescription(models.Model):
    """What the doctor wrote at the end of one consultation (one per booking)."""

    booking = models.OneToOneField(
        "bookings.Booking", on_delete=models.CASCADE, related_name="prescription"
    )
    symptoms = models.TextField(max_length=2000)
    diagnosis = models.CharField(max_length=200)
    notes = models.TextField(max_length=2000, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Prescription for booking {self.booking_id}"


class PrescriptionItem(models.Model):
    """One medicine line: what to take, how much, how often and for how long."""

    prescription = models.ForeignKey(Prescription, on_delete=models.CASCADE, related_name="items")
    medicine = models.CharField(max_length=120)
    dosage = models.CharField(max_length=60)
    frequency = models.CharField(max_length=60)
    duration = models.CharField(max_length=60)

    class Meta:
        ordering = ["pk"]

    def __str__(self):
        return self.medicine
