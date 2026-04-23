from django.db import models
from django.utils.text import slugify
from django.conf import settings
import uuid

class Category(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    icon = models.CharField(max_length=10, default='🎫')
    color = models.CharField(max_length=20, default='#c8f23e')

    class Meta:
        verbose_name = 'Catégorie'
        verbose_name_plural = 'Catégories'

    def __str__(self):
        return self.name

class OrganizerProfile(models.Model):
    STATUS_CHOICES = [('pending','En attente'),('approved','Approuvé'),('rejected','Refusé'),('suspended','Suspendu')]
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='organizer_profile')
    company_name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    logo = models.ImageField(upload_to='organizers/', blank=True, null=True)
    website = models.URLField(blank=True)
    phone = models.CharField(max_length=20, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    commission_rate = models.DecimalField(max_digits=5, decimal_places=2, default=3.00)
    total_revenue = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Profil Organisateur'

    def __str__(self):
        return self.company_name

class Event(models.Model):
    STATUS_CHOICES = [
        ('draft','Brouillon'),('published','Publié'),
        ('cancelled','Annulé'),('completed','Terminé'),
    ]
    FORMAT_CHOICES = [('presential','Présentiel'),('online','En ligne'),('hybrid','Hybride')]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organizer = models.ForeignKey(OrganizerProfile, on_delete=models.CASCADE, related_name='events')
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, related_name='events')
    title = models.CharField(max_length=200)
    slug = models.SlugField(unique=True, max_length=250)
    description = models.TextField()
    cover_image = models.ImageField(upload_to='events/', blank=True, null=True)
    venue_name = models.CharField(max_length=200)
    venue_address = models.CharField(max_length=300)
    city = models.CharField(max_length=100)
    latitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    longitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    start_datetime = models.DateTimeField()
    end_datetime = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    format = models.CharField(max_length=20, choices=FORMAT_CHOICES, default='presential')
    total_capacity = models.PositiveIntegerField(default=0)
    min_age = models.PositiveIntegerField(default=0)
    is_featured = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Événement'
        verbose_name_plural = 'Événements'
        ordering = ['start_datetime']

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        super().save(*args, **kwargs)

    @property
    def tickets_sold(self):
        return self.ticket_types.aggregate(
            total=models.Sum('tickets__quantity', filter=models.Q(tickets__status='confirmed'))
        )['total'] or 0

    @property
    def fill_rate(self):
        if self.total_capacity == 0:
            return 0
        return round((self.tickets_sold / self.total_capacity) * 100, 1)

    @property
    def min_price(self):
        prices = self.ticket_types.filter(is_active=True).values_list('price', flat=True)
        return min(prices) if prices else 0

    @property
    def is_available(self):
        return self.status == 'published' and self.tickets_sold < self.total_capacity

class TicketType(models.Model):
    TYPE_CHOICES = [
        ('standard','Standard'),('vip','VIP'),('early_bird','Early Bird'),
        ('free','Gratuit'),('group','Groupe'),('invitation','Invitation'),
    ]
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='ticket_types')
    name = models.CharField(max_length=100)
    type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='standard')
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    quantity = models.PositiveIntegerField()
    max_per_order = models.PositiveIntegerField(default=10)
    sale_start = models.DateTimeField(null=True, blank=True)
    sale_end = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['position', 'price']
        verbose_name = 'Type de billet'
        verbose_name_plural = 'Types de billets'

    def __str__(self):
        return f"{self.event.title} — {self.name}"

    @property
    def sold(self):
        return self.tickets.filter(status='confirmed').aggregate(
            total=models.Sum('quantity'))['total'] or 0

    @property
    def available(self):
        return max(0, self.quantity - self.sold)

    @property
    def is_sold_out(self):
        return self.available == 0
