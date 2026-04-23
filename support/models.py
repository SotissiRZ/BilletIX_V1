from django.db import models
from django.conf import settings
from tickets.models import Order
from events.models import Event


class SupportTicket(models.Model):
    STATUS_CHOICES = [
        ('open', 'Ouvert'),
        ('in_progress', 'En cours'),
        ('resolved', 'Résolu'),
        ('closed', 'Fermé'),
    ]
    PRIORITY_CHOICES = [('low', 'Faible'), ('normal', 'Normale'), ('high', 'Haute'), ('urgent', 'Urgente')]
    CATEGORY_CHOICES = [
        ('payment', 'Problème de paiement'),
        ('refund', 'Remboursement'),
        ('ticket', 'Problème de billet'),
        ('event', 'Question sur l\'événement'),
        ('account', 'Mon compte'),
        ('technical', 'Problème technique'),
        ('other', 'Autre'),
    ]

    reference = models.CharField(max_length=20, unique=True, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='support_tickets')
    order = models.ForeignKey(Order, on_delete=models.SET_NULL, null=True, blank=True, related_name='support_tickets')
    event = models.ForeignKey(Event, on_delete=models.SET_NULL, null=True, blank=True, related_name='support_tickets')
    name = models.CharField(max_length=200)
    email = models.EmailField()
    subject = models.CharField(max_length=300)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='other')
    message = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='open')
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default='normal')
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='assigned_tickets')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    satisfaction_score = models.PositiveSmallIntegerField(null=True, blank=True, help_text='1-5')

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Ticket support'
        verbose_name_plural = 'Tickets support'

    def save(self, *args, **kwargs):
        if not self.reference:
            import secrets
            self.reference = 'SUP-' + secrets.token_hex(4).upper()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.reference} — {self.subject[:50]}"


class SupportMessage(models.Model):
    ticket = models.ForeignKey(SupportTicket, on_delete=models.CASCADE, related_name='messages')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    content = models.TextField()
    is_staff_reply = models.BooleanField(default=False)
    attachment = models.FileField(upload_to='support/', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"Message #{self.id} — {self.ticket.reference}"


class FAQ(models.Model):
    CATEGORY_CHOICES = [
        ('achat', 'Achat & Billets'),
        ('paiement', 'Paiement & Remboursement'),
        ('organisateur', 'Organisateurs'),
        ('technique', 'Technique'),
        ('scan', 'Contrôle d\'accès'),
    ]
    question = models.CharField(max_length=500)
    answer = models.TextField()
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='achat')
    position = models.PositiveIntegerField(default=0)
    is_published = models.BooleanField(default=True)
    views = models.PositiveIntegerField(default=0)
    helpful_yes = models.PositiveIntegerField(default=0)
    helpful_no = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['category', 'position']
        verbose_name = 'FAQ'

    def __str__(self):
        return self.question[:80]
