from rest_framework import serializers
from events.models import Event, Category, TicketType, OrganizerProfile
from tickets.models import Order, OrderItem, Ticket
from accounts.models import User


class CategorySerializer(serializers.ModelSerializer):
    event_count = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ['id', 'name', 'slug', 'icon', 'color', 'event_count']

    def get_event_count(self, obj):
        return obj.events.filter(status='published').count()


class OrganizerSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrganizerProfile
        fields = ['id', 'company_name', 'description', 'logo', 'website']


class TicketTypeSerializer(serializers.ModelSerializer):
    available = serializers.ReadOnlyField()
    is_sold_out = serializers.ReadOnlyField()

    class Meta:
        model = TicketType
        fields = [
            'id', 'name', 'type', 'description', 'price',
            'quantity', 'available', 'is_sold_out', 'max_per_order',
            'sale_start', 'sale_end', 'is_active', 'position',
        ]


class EventListSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)
    organizer = OrganizerSerializer(read_only=True)
    min_price = serializers.ReadOnlyField()
    fill_rate = serializers.ReadOnlyField()
    tickets_sold = serializers.ReadOnlyField()
    is_available = serializers.ReadOnlyField()

    class Meta:
        model = Event
        fields = [
            'id', 'title', 'slug', 'category', 'organizer',
            'cover_image', 'venue_name', 'venue_address', 'city',
            'start_datetime', 'end_datetime', 'status', 'format',
            'total_capacity', 'tickets_sold', 'fill_rate', 'is_available',
            'min_price', 'is_featured', 'created_at',
        ]


class EventDetailSerializer(EventListSerializer):
    ticket_types = TicketTypeSerializer(many=True, read_only=True)

    class Meta(EventListSerializer.Meta):
        fields = EventListSerializer.Meta.fields + [
            'description', 'min_age', 'latitude', 'longitude',
            'ticket_types',
        ]


class OrderItemSerializer(serializers.ModelSerializer):
    ticket_type_name = serializers.CharField(source='ticket_type.name', read_only=True)
    subtotal = serializers.ReadOnlyField()

    class Meta:
        model = OrderItem
        fields = ['id', 'ticket_type', 'ticket_type_name', 'quantity', 'unit_price', 'subtotal']


class TicketSerializer(serializers.ModelSerializer):
    ticket_type_name = serializers.CharField(source='ticket_type.name', read_only=True)
    event_title = serializers.CharField(source='ticket_type.event.title', read_only=True)
    event_date = serializers.DateTimeField(source='ticket_type.event.start_datetime', read_only=True)

    class Meta:
        model = Ticket
        fields = [
            'id', 'ticket_type', 'ticket_type_name', 'event_title', 'event_date',
            'quantity', 'holder_name', 'holder_email', 'qr_code',
            'status', 'scanned_at', 'created_at',
        ]


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    tickets = TicketSerializer(many=True, read_only=True)
    event_title = serializers.CharField(source='event.title', read_only=True)

    class Meta:
        model = Order
        fields = [
            'id', 'reference', 'event', 'event_title', 'status',
            'subtotal', 'service_fees', 'discount', 'total',
            'promo_code', 'buyer_name', 'buyer_email', 'buyer_phone',
            'items', 'tickets', 'created_at', 'confirmed_at',
        ]
        read_only_fields = ['reference', 'status', 'created_at', 'confirmed_at']


class CreateOrderSerializer(serializers.Serializer):
    """Serializer for creating a new order via API."""
    items = serializers.ListField(
        child=serializers.DictField(child=serializers.IntegerField()),
        min_length=1,
    )
    buyer_name = serializers.CharField(max_length=200)
    buyer_email = serializers.EmailField()
    buyer_phone = serializers.CharField(max_length=20, required=False, allow_blank=True)
    promo_code = serializers.CharField(max_length=50, required=False, allow_blank=True)
    payment_method = serializers.ChoiceField(choices=['card', 'mobile_money', 'transfer'])

    def validate_items(self, value):
        for item in value:
            if 'ticket_type_id' not in item or 'quantity' not in item:
                raise serializers.ValidationError("Chaque item doit avoir 'ticket_type_id' et 'quantity'.")
            if item['quantity'] < 1:
                raise serializers.ValidationError("La quantité doit être supérieure à 0.")
        return value


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'first_name', 'last_name', 'email', 'phone', 'role', 'is_verified']
        read_only_fields = ['id', 'username', 'role', 'is_verified']


class PublicStatsSerializer(serializers.Serializer):
    """Public platform statistics."""
    total_events = serializers.IntegerField()
    total_tickets_sold = serializers.IntegerField()
    total_organizers = serializers.IntegerField()
    categories_count = serializers.IntegerField()
    cities = serializers.ListField(child=serializers.CharField())
