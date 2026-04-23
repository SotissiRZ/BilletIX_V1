from django.urls import path
from . import views
from . import exports

app_name = 'organizer'

urlpatterns = [
    # Setup & dashboard
    path('setup/',                                      views.setup,               name='setup'),
    path('dashboard/',                                  views.dashboard,           name='dashboard'),
    path('profile/',                                    views.my_profile,          name='my_profile'),
    path('finances/',                                   views.finances,            name='finances'),
    # Events
    path('events/',                                     views.event_list,          name='event_list'),
    path('events/create/',                              views.event_create,        name='event_create'),
    path('events/<uuid:pk>/',                           views.event_detail,        name='event_detail'),
    path('events/<uuid:pk>/edit/',                      views.event_edit,          name='event_edit'),
    path('events/<uuid:pk>/publish/',                   views.event_publish,       name='event_publish'),
    path('events/<uuid:pk>/unpublish/',                 views.event_unpublish,     name='event_unpublish'),
    path('events/<uuid:pk>/cancel/',                    views.event_cancel,        name='event_cancel'),
    # Ticket types
    path('events/<uuid:event_pk>/ticket-types/add/',    views.add_ticket_type,     name='add_ticket_type'),
    path('events/<uuid:event_pk>/ticket-types/<int:tt_pk>/delete/', views.delete_ticket_type, name='delete_ticket_type'),
    # Scanner
    path('scanner/',                                    views.scanner_agents,      name='scanner_agents'),
    # Exports
    path('events/<uuid:event_pk>/export/participants/', exports.export_participants, name='export_participants'),
    path('events/<uuid:event_pk>/export/orders/',       exports.export_orders,     name='export_orders'),
    path('events/<uuid:event_pk>/export/scans/',        exports.export_scan_logs,  name='export_scans'),
]
