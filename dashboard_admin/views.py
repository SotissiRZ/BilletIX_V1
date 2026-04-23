from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.db.models import Sum, Count, Q
from django.utils import timezone
from django.contrib import messages
from events.models import Event, OrganizerProfile, Category
from tickets.models import Order, Ticket
from accounts.models import User
from scanner.models import ScanLog
from datetime import timedelta, date


def admin_required(view_func):
    @login_required
    def wrapper(request, *args, **kwargs):
        if request.user.role != 'admin' and not request.user.is_superuser:
            return redirect('events:home')
        return view_func(request, *args, **kwargs)
    return wrapper


@admin_required
def dashboard(request):
    today = date.today()
    thirty_days_ago = today - timedelta(days=30)

    stats = {
        'total_revenue': Order.objects.filter(status='confirmed').aggregate(t=Sum('subtotal'))['t'] or 0,
        'total_orders': Order.objects.filter(status='confirmed').count(),
        'total_users': User.objects.count(),
        'active_events': Event.objects.filter(status='published').count(),
        'pending_organizers': OrganizerProfile.objects.filter(status='pending').count(),
        'pending_refunds': Order.objects.filter(status='cancelled').count(),
        'tickets_sold': Ticket.objects.filter(status__in=['valid', 'used']).count(),
        'total_organizers': OrganizerProfile.objects.filter(status='approved').count(),
        'platform_revenue': float(Order.objects.filter(status='confirmed').aggregate(t=Sum('service_fees'))['t'] or 0),
    }

    # Monthly revenue last 6 months
    monthly_data = []
    for i in range(5, -1, -1):
        d = today.replace(day=1) - timedelta(days=i*30)
        m_orders = Order.objects.filter(
            status='confirmed',
            created_at__year=d.year,
            created_at__month=d.month
        )
        monthly_data.append({
            'month': d.strftime('%b'),
            'revenue': float(m_orders.aggregate(t=Sum('subtotal'))['t'] or 0),
            'orders': m_orders.count(),
        })

    recent_orders = Order.objects.filter(status='confirmed').select_related('event', 'user').order_by('-created_at')[:12]
    recent_users = User.objects.order_by('-date_joined')[:8]
    pending_kyc = OrganizerProfile.objects.filter(status='pending').select_related('user')[:5]
    top_events = Event.objects.filter(status='published').select_related('category', 'organizer').order_by('-created_at')[:8]

    ctx = {
        'stats': stats,
        'monthly_data': monthly_data,
        'recent_orders': recent_orders,
        'recent_users': recent_users,
        'pending_kyc': pending_kyc,
        'top_events': top_events,
    }
    return render(request, 'dashboard_admin/dashboard.html', ctx)


@admin_required
def users_list(request):
    qs = User.objects.order_by('-date_joined')
    q = request.GET.get('q', '')
    role = request.GET.get('role', '')
    if q:
        qs = qs.filter(Q(username__icontains=q) | Q(email__icontains=q) | Q(first_name__icontains=q))
    if role:
        qs = qs.filter(role=role)
    return render(request, 'dashboard_admin/users.html', {'users': qs, 'q': q, 'active_role': role})


@admin_required
def organizers_list(request):
    status_filter = request.GET.get('status', '')
    qs = OrganizerProfile.objects.select_related('user').order_by('-created_at')
    if status_filter:
        qs = qs.filter(status=status_filter)
    return render(request, 'dashboard_admin/organizers.html', {'organizers': qs, 'active_status': status_filter})


@admin_required
def approve_organizer(request, pk):
    org = get_object_or_404(OrganizerProfile, pk=pk)
    org.status = 'approved'
    org.save()
    org.user.role = 'organizer'
    org.user.save()
    messages.success(request, f"Organisateur '{org.company_name}' approuvé !")
    return redirect('dashboard_admin:organizers')


@admin_required
def reject_organizer(request, pk):
    org = get_object_or_404(OrganizerProfile, pk=pk)
    org.status = 'rejected'
    org.save()
    messages.warning(request, f"Organisateur '{org.company_name}' rejeté.")
    return redirect('dashboard_admin:organizers')


@admin_required
def events_list(request):
    qs = Event.objects.select_related('category', 'organizer').order_by('-created_at')
    status_filter = request.GET.get('status', '')
    if status_filter:
        qs = qs.filter(status=status_filter)
    return render(request, 'dashboard_admin/events.html', {'events': qs, 'active_status': status_filter})


@admin_required
def orders_list(request):
    qs = Order.objects.select_related('event', 'user').order_by('-created_at')
    status_filter = request.GET.get('status', '')
    if status_filter:
        qs = qs.filter(status=status_filter)
    return render(request, 'dashboard_admin/orders.html', {'orders': qs, 'active_status': status_filter})


@admin_required
def platform_settings(request):
    return render(request, 'dashboard_admin/settings.html')
