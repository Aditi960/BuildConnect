import os
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.shortcuts import render
from django.http import FileResponse, Http404


def handler403(request, exception=None):
    return render(request, '403.html', status=403)


def handler404(request, exception=None):
    return render(request, '404.html', status=404)


def favicon_view(request):
    """Serve favicon.ico directly at root URL with HTTP 200."""
    favicon_path = settings.BASE_DIR / 'static' / 'img' / 'favicon.ico'
    if os.path.exists(favicon_path):
        return FileResponse(open(favicon_path, 'rb'), content_type='image/x-icon')
    raise Http404('Favicon not found')


urlpatterns = [
    path('favicon.ico', favicon_view, name='favicon'),
    path('accounts/', include('accounts.urls', namespace='accounts')),
    path('', include('materials.urls', namespace='materials')),
    path('offers/', include('offers.urls', namespace='offers')),
    path('reservations/', include('reservations.urls', namespace='reservations')),
    path('payments/', include('payments.urls', namespace='payments')),
    path('notifications/', include('notifications.urls', namespace='notifications')),
    path('reviews/', include('reviews.urls', namespace='reviews')),
    path('reports/', include('reports.urls', namespace='reports')),
    path('admin/', admin.site.urls),
]

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATICFILES_DIRS[0])
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

handler403 = handler403
handler404 = handler404
