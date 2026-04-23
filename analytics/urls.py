from django.urls import path
from . import views

app_name = 'analytics'

urlpatterns = [
    path('platform/', views.platform_analytics, name='platform'),
    path('organizer/', views.organizer_analytics, name='organizer'),
]
