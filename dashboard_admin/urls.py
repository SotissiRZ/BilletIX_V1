from django.urls import path
from . import views

app_name = 'dashboard_admin'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('users/', views.users_list, name='users'),
    path('organizers/', views.organizers_list, name='organizers'),
    path('organizers/<int:pk>/approve/', views.approve_organizer, name='approve_organizer'),
    path('organizers/<int:pk>/reject/', views.reject_organizer, name='reject_organizer'),
    path('events/', views.events_list, name='events'),
    path('orders/', views.orders_list, name='orders'),
    path('settings/', views.platform_settings, name='settings'),
]

from organizer import exports

# Admin export endpoints
urlpatterns += [
    path('export/orders/', exports.export_all_orders, name='export_orders'),
    path('export/users/', exports.export_users, name='export_users'),
]
