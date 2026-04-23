from django.contrib import admin
from .models import AffiliateLink, AffiliateClick, AffiliateConversion

@admin.register(AffiliateLink)
class AffiliateLinkAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'affiliate', 'organizer', 'commission_rate', 'clicks', 'conversions', 'total_commission_earned', 'status')
    list_filter = ('status',)
    search_fields = ('code', 'name', 'affiliate__username')
    readonly_fields = ('code', 'clicks', 'conversions', 'total_revenue_generated', 'total_commission_earned')

@admin.register(AffiliateConversion)
class AffiliateConversionAdmin(admin.ModelAdmin):
    list_display = ('link', 'order', 'order_amount', 'commission_amount', 'commission_paid', 'created_at')
    list_filter = ('commission_paid',)
