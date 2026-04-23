from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'events', views.EventViewSet, basename='event')
router.register(r'categories', views.CategoryViewSet, basename='category')
router.register(r'orders', views.OrderViewSet, basename='order')

urlpatterns = [
    path('', include(router.urls)),
    # Auth
    path('me/', views.MeView.as_view(), name='api-me'),
    # Tickets
    path('tickets/', views.MyTicketsView.as_view(), name='api-tickets'),
    # Promo
    path('promos/validate/', views.ValidatePromoViewPublic.as_view(), name='api-promo-validate'),
    # Scanner
    path('scanner/scan/', views.ScanTicketView.as_view(), name='api-scan'),
    path('scanner/stats/<slug:event_slug>/', views.ScanStatsView.as_view(), name='api-scan-stats'),
    # Stats
    path('stats/', views.PlatformStatsView.as_view(), name='api-stats'),
    # Organizer
    path('organizer/dashboard/', views.OrganizerDashboardView.as_view(), name='api-organizer-dashboard'),
]

from django.views.generic import TemplateView
urlpatterns += [
    path('docs/', __import__('api.views', fromlist=['api_docs']).api_docs, name='api-docs'),
]
