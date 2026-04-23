# Models supplémentaires pour l'espace organisateur
# Les modèles principaux sont dans events/models.py
from django.db import models
from django.conf import settings
from events.models import OrganizerProfile

class KYCDocument(models.Model):
    TYPE_CHOICES = [('id','Pièce d\'identité'),('rc','Registre de commerce'),('rib','RIB bancaire'),('other','Autre')]
    organizer = models.ForeignKey(OrganizerProfile, on_delete=models.CASCADE, related_name='documents')
    type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    file = models.FileField(upload_to='kyc/')
    verified = models.BooleanField(default=False)
    uploaded_at = models.DateTimeField(auto_now_add=True)

class Payout(models.Model):
    STATUS_CHOICES = [('pending','En attente'),('processed','Traité'),('failed','Échoué')]
    organizer = models.ForeignKey(OrganizerProfile, on_delete=models.CASCADE, related_name='payouts')
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    reference = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Reversement {self.amount} MAD — {self.organizer}"
