from django.conf import settings
from django.db import models

from accounts.models import Role


class Complaint(models.Model):
    """A message to the SmartCare admin from any user; the admin answers once."""

    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="complaints"
    )
    role = models.CharField(max_length=10, choices=Role.choices)  # sender's role when filed
    message = models.TextField(max_length=2000)
    reply = models.TextField(max_length=2000, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    replied_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Complaint {self.pk} from {self.sender}"
