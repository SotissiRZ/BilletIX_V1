from django.db import models
from django.conf import settings
from events.models import Event

class ScanLog(models.Model):
    RESULT_CHOICES = [('valid','Valide'),('already_used','Déjà scanné'),('invalid','Invalide'),('cancelled','Annulé')]
    ticket_id = models.CharField(max_length=100)
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='scan_logs')
    scanned_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    result = models.CharField(max_length=20, choices=RESULT_CHOICES)
    gate = models.CharField(max_length=50, blank=True)
    scanned_at = models.DateTimeField(auto_now_add=True)
    device_info = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ['-scanned_at']
        verbose_name = 'Log de scan'
