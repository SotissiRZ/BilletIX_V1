from django.db import models
from django.conf import settings
from events.models import Event


class PageView(models.Model):
    """Track page views for SEO and conversion analysis."""
    path = models.CharField(max_length=500)
    event = models.ForeignKey(Event, on_delete=models.CASCADE, null=True, blank=True, related_name='page_views')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    session_key = models.CharField(max_length=100, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=500, blank=True)
    referrer = models.URLField(blank=True)
    utm_source = models.CharField(max_length=100, blank=True)
    utm_medium = models.CharField(max_length=100, blank=True)
    utm_campaign = models.CharField(max_length=100, blank=True)
    viewed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-viewed_at']
        indexes = [
            models.Index(fields=['path', 'viewed_at']),
            models.Index(fields=['event', 'viewed_at']),
        ]


class ConversionFunnel(models.Model):
    """Track conversion steps: view → checkout → payment → confirm."""
    STEP_CHOICES = [
        ('event_view', 'Vue événement'),
        ('checkout_start', 'Début checkout'),
        ('checkout_step2', 'Participants'),
        ('payment_start', 'Paiement'),
        ('order_confirmed', 'Commande confirmée'),
    ]
    session_key = models.CharField(max_length=100)
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='funnel_steps')
    step = models.CharField(max_length=20, choices=STEP_CHOICES)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=['session_key', 'event', 'step'])]


class RevenueReport(models.Model):
    """Cached daily revenue reports for fast dashboard loading."""
    date = models.DateField(unique=True)
    gross_revenue = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    net_revenue = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    platform_fees = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    orders_count = models.PositiveIntegerField(default=0)
    tickets_sold = models.PositiveIntegerField(default=0)
    new_users = models.PositiveIntegerField(default=0)
    events_published = models.PositiveIntegerField(default=0)
    generated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-date']
        verbose_name = 'Rapport journalier'
