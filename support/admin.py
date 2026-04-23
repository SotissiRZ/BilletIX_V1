from django.contrib import admin
from django.utils import timezone
from .models import SupportTicket, SupportMessage, FAQ


class SupportMessageInline(admin.TabularInline):
    model = SupportMessage
    extra = 1
    fields = ('author', 'content', 'is_staff_reply', 'created_at')
    readonly_fields = ('created_at',)


@admin.register(SupportTicket)
class SupportTicketAdmin(admin.ModelAdmin):
    list_display = ('reference', 'subject', 'name', 'email', 'category', 'status', 'priority', 'created_at')
    list_filter = ('status', 'priority', 'category')
    search_fields = ('reference', 'name', 'email', 'subject')
    readonly_fields = ('reference', 'created_at', 'updated_at')
    inlines = [SupportMessageInline]

    def save_model(self, request, obj, form, change):
        if obj.status == 'resolved' and not obj.resolved_at:
            obj.resolved_at = timezone.now()
        super().save_model(request, obj, form, change)


@admin.register(FAQ)
class FAQAdmin(admin.ModelAdmin):
    list_display = ('question', 'category', 'position', 'views', 'helpful_yes', 'helpful_no', 'is_published')
    list_filter = ('category', 'is_published')
    list_editable = ('position', 'is_published')
    search_fields = ('question', 'answer')
