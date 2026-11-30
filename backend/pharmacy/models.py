from django.conf import settings
from django.db import models


class Pharmacy(models.Model):
    """A pharmacy at one hospital; patients forward their prescriptions to it."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="pharmacy"
    )
    hospital = models.ForeignKey(
        "hospitals.Hospital", on_delete=models.CASCADE, related_name="pharmacies"
    )
    name = models.CharField(max_length=120)
    phone = models.CharField(max_length=30)
    email = models.EmailField()

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "pharmacies"

    def __str__(self):
        return self.name


class RequestStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    ACCEPTED = "accepted", "Accepted"
    REJECTED = "rejected", "Rejected"
    PAID = "paid", "Paid"


OPEN_STATUSES = (RequestStatus.PENDING, RequestStatus.ACCEPTED, RequestStatus.PAID)


class PharmacyRequest(models.Model):
    """A patient asks one pharmacy to fill a prescription; the pharmacy prices it or says no.

    pending -> accepted (amount set) -> paid -> collected (``collected_at``), or pending ->
    rejected, after which the patient may forward the prescription again.
    """

    prescription = models.ForeignKey(
        "prescriptions.Prescription", on_delete=models.CASCADE, related_name="pharmacy_requests"
    )
    pharmacy = models.ForeignKey(Pharmacy, on_delete=models.CASCADE, related_name="requests")
    amount = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    status = models.CharField(
        max_length=10, choices=RequestStatus.choices, default=RequestStatus.PENDING
    )
    created_at = models.DateTimeField(auto_now_add=True)
    responded_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    collected_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["prescription"],
                condition=models.Q(status__in=OPEN_STATUSES),
                name="one_open_request_per_prescription",
            ),
        ]

    def __str__(self):
        return f"Request {self.pk} · {self.pharmacy} · {self.status}"
