def unread_notifications(request):
    """Context processor that returns the unread notification count for the current user."""
    if request.user.is_authenticated:
        try:
            from notifications.models import Notification
            count = Notification.objects.filter(recipient=request.user, is_read=False).count()
        except Exception:
            count = 0
    else:
        count = 0
    return {'unread_count': count}
