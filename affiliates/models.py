import secrets
from django.db import models
from django.conf import settings
from events.models import Event, OrganizerProfile


class AffiliateLink(models.Model):
    """Trackable affiliate link for event promotion."""
    STATUS_CHOICES = [('active', 'Actif'), ('paused', 'En pause'), ('expired', 'Expiré')]

    organizer = models.ForeignKey(OrganizerProfile, on_delete=models.CASCADE, related_name='affiliate_links')
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='affiliate_links', null=True, blank=True)
    affiliate = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='affiliate_links')
    code = models.CharField(max_length=20, unique=True, editable=False)
    name = models.CharField(max_length=100, help_text='Ex: Influencer Instagram @name')
    commission_rate = models.DecimalField(max_digits=5, decimal_places=2, default=5.00, help_text='% sur les ventes via ce lien')
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='active')
    clicks = models.PositiveIntegerField(default=0)
    conversions = models.PositiveIntegerField(default=0)
    total_revenue_generated = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_commission_earned = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Lien affilié'
        verbose_name_plural = 'Liens affiliés'
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = 'AFF' + secrets.token_hex(4).upper()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.code} — {self.affiliate.username} ({self.commission_rate}%)"

    @property
    def conversion_rate(self):
        if self.clicks == 0:
            return 0
        return round((self.conversions / self.clicks) * 100, 1)

    def get_tracking_url(self, request=None):
        base = f'/affiliates/track/{self.code}/'
        if request:
            return request.build_absolute_uri(base)
        return f'https://billetix.ma{base}'


class AffiliateClick(models.Model):
    """Log of each click on an affiliate link."""
    link = models.ForeignKey(AffiliateLink, on_delete=models.CASCADE, related_name='click_logs')
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=500, blank=True)
    referrer = models.URLField(blank=True)
    session_key = models.CharField(max_length=100, blank=True)
    converted = models.BooleanField(default=False)
    clicked_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-clicked_at']


class AffiliateConversion(models.Model):
    """A sale attributed to an affiliate link."""
    link = models.ForeignKey(AffiliateLink, on_delete=models.CASCADE, related_name='conversions_list')
    order = models.OneToOneField('tickets.Order', on_delete=models.CASCADE, related_name='affiliate_conversion')
    order_amount = models.DecimalField(max_digits=10, decimal_places=2)
    commission_amount = models.DecimalField(max_digits=10, decimal_places=2)
    commission_paid = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Conversion affiliée'

    def __str__(self):
        return f"{self.link.code} → {self.order.reference} ({self.commission_amount} MAD)"
