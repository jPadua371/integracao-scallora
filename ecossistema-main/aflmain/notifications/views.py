from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import Notification, NotificationTransition


@login_required
def notification_list(request):
    queryset = Notification.objects.filter(user=request.user).order_by("-occurred_at", "-pk")
    page = Paginator(queryset, 25).get_page(request.GET.get("page"))
    return render(request, "notifications/list.html", {"page_obj": page})


@login_required
def notification_detail(request, pk):
    notification = get_object_or_404(Notification, pk=pk, user=request.user)
    transitions = notification.transitions.all()
    return render(request, "notifications/detail.html", {
        "notification": notification,
        "transitions": transitions,
    })


@login_required
@require_POST
def mark_notification_read(request, pk):
    with transaction.atomic():
        notification = get_object_or_404(
            Notification.objects.select_for_update(), pk=pk, user=request.user
        )
        if not notification.is_read:
            notification.is_read = True
            notification.read_at = timezone.now()
            notification.save(update_fields=["is_read", "read_at", "updated_at"])
            NotificationTransition.objects.create(
                notification=notification,
                action="marked_read",
                details={"source": "user_action"},
            )
    return redirect("notifications:detail", pk=pk)


@login_required
@require_POST
def mark_all_notifications_read(request):
    with transaction.atomic():
        unread = list(
            Notification.objects.select_for_update().filter(
                user=request.user, is_read=False
            ).only("id")
        )
        now = timezone.now()
        ids = [item.pk for item in unread]
        if ids:
            Notification.objects.filter(user=request.user, pk__in=ids).update(
                is_read=True, read_at=now, updated_at=now
            )
            NotificationTransition.objects.bulk_create([
                NotificationTransition(
                    notification_id=notification_id,
                    action="marked_read",
                    details={"source": "mark_all_action"},
                )
                for notification_id in ids
            ])
    return redirect("notifications:list")
