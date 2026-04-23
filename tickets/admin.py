from django.contrib import admin
from .models import Order, OrderItem, Ticket, PromoCode


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    fields = ('ticket_type', 'quantity', 'unit_price', 'get_subtotal')
    readonly_fields = ('get_subtotal',)

    def get_subtotal(self, obj):
        return f"{obj.subtotal} MAD" if obj.pk else "—"
    get_subtotal.short_description = "Sous-total" 


class TicketInline(admin.TabularInline):
    model = Ticket
    extra = 0
    readonly_fields = ('id', 'status', 'scanned_at')


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('reference', 'buyer_name', 'buyer_email', 'event', 'total', 'status', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('reference', 'buyer_name', 'buyer_email')
    readonly_fields = ('reference', 'created_at', 'confirmed_at')
    inlines = [OrderItemInline, TicketInline]
    date_hierarchy = 'created_at'

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('event', 'user')


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ('id', 'holder_name', 'ticket_type', 'status', 'scanned_at', 'created_at')
    list_filter = ('status', 'ticket_type__event')
    search_fields = ('holder_name', 'holder_email', 'order__reference')
    readonly_fields = ('id', 'qr_code', 'scanned_at', 'scanned_by')


@admin.register(PromoCode)
class PromoCodeAdmin(admin.ModelAdmin):
    list_display = ('code', 'type', 'value', 'organizer', 'used_count', 'max_uses', 'is_active', 'valid_until')
    list_filter = ('type', 'is_active')
    search_fields = ('code',)
