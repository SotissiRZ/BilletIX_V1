from django.db import models
from django.conf import settings

class Notification(models.Model):
    TYPE_CHOICES = [
        ('order_confirmed', 'Commande confirmée'),
        ('ticket_generated', 'Billet généré'),
        ('event_reminder', 'Rappel événement'),
        ('event_cancelled', 'Événement annulé'),
        ('refund_processed', 'Remboursement traité'),
        ('promo_code', 'Code promo'),
        ('system', 'Système'),
    ]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    type = models.CharField(max_length=30, choices=TYPE_CHOICES)
    title = models.CharField(max_length=200)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    action_url = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Notification'

    def __str__(self):
        return f"{self.type} → {self.user.username}: {self.title}"


class EmailLog(models.Model):
    STATUS_CHOICES = [('sent', 'Envoyé'), ('failed', 'Échoué'), ('pending', 'En attente')]
    recipient = models.EmailField()
    subject = models.CharField(max_length=200)
    body_preview = models.TextField(max_length=500)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending')
    sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    error_message = models.TextField(blank=True)

    class Meta:
        ordering = ['-created_at']
