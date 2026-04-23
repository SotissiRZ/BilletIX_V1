from django.db import models
from tickets.models import Order

class Payment(models.Model):
    METHOD_CHOICES = [('card','Carte bancaire'),('mobile_money','Mobile Money'),('transfer','Virement')]
    STATUS_CHOICES = [('pending','En attente'),('success','Succès'),('failed','Échoué'),('refunded','Remboursé')]
    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name='payment')
    method = models.CharField(max_length=20, choices=METHOD_CHOICES)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    gateway_reference = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
