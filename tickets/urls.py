from django.urls import path
from . import views

app_name = 'tickets'

urlpatterns = [
    path('<slug:slug>/checkout/', views.checkout, name='checkout'),
    path('<slug:slug>/process/', views.checkout_process, name='process'),
    path('confirmation/<uuid:pk>/', views.confirmation, name='confirmation'),
    path('my-tickets/', views.my_tickets, name='my_tickets'),
    path('api/validate-promo/', views.validate_promo, name='validate_promo'),
]
