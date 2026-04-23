from django.contrib import admin
from .models import PageView, RevenueReport

@admin.register(RevenueReport)
class RevenueReportAdmin(admin.ModelAdmin):
    list_display = ('date', 'gross_revenue', 'net_revenue', 'orders_count', 'tickets_sold', 'new_users')
    readonly_fields = ('generated_at',)

@admin.register(PageView)
class PageViewAdmin(admin.ModelAdmin):
    list_display = ('path', 'event', 'user', 'utm_source', 'viewed_at')
    list_filter = ('utm_source', 'utm_medium')
    readonly_fields = ('viewed_at',)
