from django.contrib import admin
from .models import Category, OrganizerProfile, Event, TicketType

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name','slug','icon')
    prepopulated_fields = {'slug': ('name',)}

class TicketTypeInline(admin.TabularInline):
    model = TicketType
    extra = 1

@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ('title','organizer','category','city','start_datetime','status','is_featured')
    list_filter = ('status','category','city','is_featured')
    search_fields = ('title','venue_name','city')
    prepopulated_fields = {'slug': ('title',)}
    inlines = [TicketTypeInline]

@admin.register(OrganizerProfile)
class OrganizerProfileAdmin(admin.ModelAdmin):
    list_display = ('company_name','user','status','commission_rate','total_revenue')
    list_filter = ('status',)
