from django.urls import path
from . import views

app_name = 'scanner'

urlpatterns = [
    path('<slug:event_slug>/', views.scanner_app, name='app'),
    path('api/scan/', views.scan_ticket, name='scan'),
    path('api/stats/<slug:event_slug>/', views.scan_stats, name='stats'),
]
