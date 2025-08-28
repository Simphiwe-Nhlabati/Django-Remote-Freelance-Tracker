from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from .models import Notification


def emit_notification(*, recipient, sender, notification_type, message, project=None, payload=None):
    """Create a Notification and emit it over Channels to the user's group.

    payload: optional dict sent over WS; if omitted, a default is constructed.
    """
    notif = Notification.objects.create(
        recipient=recipient,
        sender=sender,
        project=project,
        notification_type=notification_type,
        message=message,
    )

    data = payload or {
        'id': str(notif.id),
        'notification_type': notif.notification_type,
        'message': notif.message,
        'project': str(notif.project_id) if notif.project_id else None,
        'created_at': notif.created_at.isoformat(),
        'is_read': notif.is_read,
    }

    channel_layer = get_channel_layer()
    if channel_layer is None:
        return notif

    group = f"user_{recipient.id}_notifications"
    async_to_sync(channel_layer.group_send)(group, {
        'type': 'notify',
        'payload': data,
    })
    return notif
