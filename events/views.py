from django.shortcuts import render, get_object_or_404
from django.db.models import Q
from .models import Event, Category

def home(request):
    featured = Event.objects.filter(status='published', is_featured=True).select_related('category','organizer')[:6]
    upcoming = Event.objects.filter(status='published').select_related('category','organizer').order_by('start_datetime')[:8]
    categories = Category.objects.all()
    context = {'featured': featured, 'upcoming': upcoming, 'categories': categories}
    return render(request, 'events/home.html', context)

def event_list(request):
    qs = Event.objects.filter(status='published').select_related('category','organizer')
    q = request.GET.get('q','')
    city = request.GET.get('city','')
    cat = request.GET.get('category','')
    if q:
        qs = qs.filter(Q(title__icontains=q)|Q(venue_name__icontains=q)|Q(city__icontains=q))
    if city:
        qs = qs.filter(city__icontains=city)
    if cat:
        qs = qs.filter(category__slug=cat)
    categories = Category.objects.all()
    return render(request, 'events/list.html', {'events': qs, 'categories': categories, 'q': q, 'city': city, 'active_cat': cat})

def event_detail(request, slug):
    event = get_object_or_404(Event, slug=slug, status='published')
    ticket_types = event.ticket_types.filter(is_active=True)
    similar = Event.objects.filter(status='published', category=event.category).exclude(pk=event.pk)[:3]
    return render(request, 'events/detail.html', {'event': event, 'ticket_types': ticket_types, 'similar': similar})
