from django.urls import path
from . import views

app_name = 'affiliates'

urlpatterns = [
    path('track/<str:code>/', views.track_click, name='track'),
    path('dashboard/', views.my_affiliate_links, name='dashboard'),
    path('create/', views.create_affiliate_link, name='create'),
    path('api/stats/<str:code>/', views.affiliate_stats_api, name='stats'),
]
