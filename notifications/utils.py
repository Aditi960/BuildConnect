from .models import Notification


def send_notification(recipient, notification_type, title, message, link=''):
    """Create an in-app notification for a user."""
    try:
        return Notification.objects.create(
            recipient=recipient,
            notification_type=notification_type,
            title=title,
            message=message,
            link=link
        )
    except Exception as e:
        print(f"Error sending notification: {e}")
        return None
