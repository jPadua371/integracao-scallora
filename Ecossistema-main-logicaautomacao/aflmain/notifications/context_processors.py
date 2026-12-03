def notification_summary(request):
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return {"notification_unread_count": 0}
    from .models import Notification

    return {
        "notification_unread_count": Notification.objects.filter(
            user=user, is_read=False
        ).count()
    }
