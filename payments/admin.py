from django.contrib import admin
from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('order', 'method', 'amount', 'status', 'gateway_reference', 'created_at')
    list_filter = ('method', 'status')
    search_fields = ('order__reference', 'gateway_reference')
    readonly_fields = ('created_at', 'completed_at')
