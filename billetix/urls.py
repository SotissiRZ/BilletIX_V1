from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

admin.site.site_header = 'BilletiX Administration'
admin.site.site_title = 'BilletiX Admin'
admin.site.index_title = 'Tableau de bord'

urlpatterns = [
    path('admin/', admin.site.urls),
    # Public site
    path('', include('events.urls')),
    path('accounts/', include('accounts.urls')),
    path('tickets/', include('tickets.urls')),
    path('organizer/', include('organizer.urls')),
    path('payments/', include('payments.urls')),
    path('scanner/', include('scanner.urls')),
    # Extended features
    path('affiliates/', include('affiliates.urls')),
    path('support/', include('support.urls')),
    path('notifications/', include('notifications.urls')),
    path('analytics/', include('analytics.urls')),
    # REST API v1
    path('api/v1/', include('api.urls')),
    # Admin dashboard
    path('dashboard/', include('dashboard_admin.urls')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
