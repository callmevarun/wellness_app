from django.db import transaction
from django.utils import timezone

from .models import Notification


def mark_read(user, notification_id):
    """Marks one of the user's own notifications as read. Returns it, or None if it is not theirs or does not exist."""
    with transaction.atomic():
        notification = Notification.objects.select_for_update().filter(pk=notification_id, user=user).first()
        if notification is None:
            return None                                 # same answer for "missing" and "someone else's"
        if not notification.is_read:                    # already read: leave read_at as it was
            notification.is_read = True
            notification.read_at = timezone.now()
            notification.save(update_fields=["is_read", "read_at"])
        return notification


def mark_all_read(user):
    """Marks all of the user's unread notifications as read. Returns how many changed."""
    return Notification.objects.filter(user=user, is_read=False).update(is_read=True, read_at=timezone.now())