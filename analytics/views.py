from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.db.models import Sum, Count
from django.utils import timezone
from datetime import timedelta, date
from .models import PageView, RevenueReport
from events.models import Event, OrganizerProfile
from tickets.models import Order


def require_admin(view_func):
    @login_required
    def wrapper(request, *args, **kwargs):
        if not (request.user.role == 'admin' or request.user.is_superuser):
            return JsonResponse({'error': 'Forbidden'}, status=403)
        return view_func(request, *args, **kwargs)
    return wrapper


@require_admin
def platform_analytics(request):
    """Full platform analytics dashboard."""
    today = date.today()
    period = int(request.GET.get('days', 30))
    start = today - timedelta(days=period)

    orders = Order.objects.filter(status='confirmed', created_at__date__gte=start)
    daily = []
    for i in range(period - 1, -1, -1):
        d = today - timedelta(days=i)
        day_orders = orders.filter(created_at__date=d)
        daily.append({
            'date': d.isoformat(),
            'label': d.strftime('%d %b'),
            'revenue': float(day_orders.aggregate(t=Sum('subtotal'))['t'] or 0),
            'orders': day_orders.count(),
        })

    # Top events by revenue
    top_events = (
        Event.objects.filter(status='published')
        .annotate(revenue=Sum('orders__subtotal', filter=~__import__('django.db.models', fromlist=['Q']).Q()))
        .order_by('-orders__created_at')[:5]
    )

    # Traffic sources
    views_period = PageView.objects.filter(viewed_at__date__gte=start)
    sources = (
        views_period.exclude(utm_source='')
        .values('utm_source')
        .annotate(count=Count('id'))
        .order_by('-count')[:10]
    )

    return JsonResponse({
        'period_days': period,
        'summary': {
            'total_revenue': float(orders.aggregate(t=Sum('subtotal'))['t'] or 0),
            'total_orders': orders.count(),
            'platform_fees': float(orders.aggregate(t=Sum('service_fees'))['t'] or 0),
            'page_views': views_period.count(),
            'unique_visitors': views_period.values('session_key').distinct().count(),
        },
        'daily': daily,
        'top_utm_sources': list(sources),
    })


@login_required
def organizer_analytics(request):
    """Analytics for a specific organizer."""
    try:
        org = request.user.organizer_profile
    except OrganizerProfile.DoesNotExist:
        return JsonResponse({'error': 'Not an organizer'}, status=403)

    period = int(request.GET.get('days', 30))
    today = date.today()
    start = today - timedelta(days=period)

    orders = Order.objects.filter(event__organizer=org, status='confirmed', created_at__date__gte=start)

    # Page views for organizer events
    event_slugs = org.events.values_list('slug', flat=True)
    views = PageView.objects.filter(
        path__in=[f'/events/{s}/' for s in event_slugs],
        viewed_at__date__gte=start
    )

    daily = []
    for i in range(period - 1, -1, -1):
        d = today - timedelta(days=i)
        day_orders = orders.filter(created_at__date=d)
        day_views = views.filter(viewed_at__date=d)
        daily.append({
            'date': d.isoformat(),
            'label': d.strftime('%d %b'),
            'revenue': float(day_orders.aggregate(t=Sum('subtotal'))['t'] or 0),
            'orders': day_orders.count(),
            'views': day_views.count(),
        })

    return JsonResponse({
        'period_days': period,
        'summary': {
            'total_revenue': float(orders.aggregate(t=Sum('subtotal'))['t'] or 0),
            'total_orders': orders.count(),
            'page_views': views.count(),
        },
        'daily': daily,
    })
