from django.urls import path
from . import views

app_name = 'support'

urlpatterns = [
    path('', views.help_center, name='help_center'),
    path('faq/<int:pk>/', views.faq_detail, name='faq_detail'),
    path('faq/<int:pk>/helpful/', views.faq_helpful, name='faq_helpful'),
    path('ticket/create/', views.create_ticket, name='create_ticket'),
    path('ticket/<int:pk>/', views.ticket_detail, name='ticket_detail'),
    path('my-tickets/', views.my_tickets, name='my_tickets'),
]
