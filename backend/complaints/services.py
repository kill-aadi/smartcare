"""Complaints: anyone files one, the admin replies once and the sender is emailed."""

from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from accounts.models import Role, User
from complaints.models import Complaint
from core.exceptions import DomainError, NotAllowed


class EmptyMessage(DomainError):
    code = "empty_message"


class AlreadyReplied(DomainError):
    code = "already_replied"
    status = 409


def file_complaint(sender: User, message: str) -> Complaint:
    message = message.strip()
    if not message:
        raise EmptyMessage("Write what went wrong before sending.")
    return Complaint.objects.create(sender=sender, role=sender.role, message=message)


@transaction.atomic
def reply_to_complaint(admin: User, complaint: Complaint, reply: str) -> Complaint:
    if admin.role != Role.ADMIN:
        raise NotAllowed("Only the SmartCare admin can reply to complaints.")
    reply = reply.strip()
    if not reply:
        raise EmptyMessage("Write a reply before sending.")
    complaint = Complaint.objects.select_for_update().select_related("sender").get(pk=complaint.pk)
    if complaint.replied_at:
        raise AlreadyReplied("This complaint already has a reply.")
    complaint.reply, complaint.replied_at = reply, timezone.now()
    complaint.save(update_fields=["reply", "replied_at"])
    # v1 uses Django's console email backend; v2 swaps in a real provider.
    send_mail(
        subject="SmartCare: reply to your complaint",
        message=f"You wrote:\n\n{complaint.message}\n\nThe SmartCare admin replied:\n\n{reply}",
        from_email=None,
        recipient_list=[complaint.sender.email],
    )
    return complaint
