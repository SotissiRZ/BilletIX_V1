from django.contrib import admin
from .models import ScanLog


@admin.register(ScanLog)
class ScanLogAdmin(admin.ModelAdmin):
    list_display = ('ticket_id', 'event', 'result', 'gate', 'scanned_by', 'scanned_at')
    list_filter = ('result', 'event', 'gate')
    search_fields = ('ticket_id',)
    readonly_fields = ('scanned_at',)
    date_hierarchy = 'scanned_at'
