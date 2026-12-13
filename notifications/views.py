from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.contrib import messages
from .models import Notification


@login_required
def notification_list(request):
    """View paginated in-app notifications and mark visible ones as read."""
    notif_qs = Notification.objects.filter(recipient=request.user)
    paginator = Paginator(notif_qs, 15)
    page_obj = paginator.get_page(request.GET.get('page'))

    # Mark all items on the current page as read
    unread_ids = [n.id for n in page_obj if not n.is_read]
    if unread_ids:
        Notification.objects.filter(id__in=unread_ids).update(is_read=True)

    return render(request, 'notifications/list.html', {
        'notifications': page_obj,
        'page_obj': page_obj,
    })


@login_required
def mark_all_read(request):
    """Mark all notifications for the current user as read."""
    if request.method == 'POST':
        Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
        messages.success(request, 'All notifications marked as read.')
    return redirect('notifications:list')
