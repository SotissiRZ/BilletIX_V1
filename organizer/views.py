from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.db.models import Sum, Count
from django.contrib import messages
from django.utils import timezone
from django.http import JsonResponse
from events.models import OrganizerProfile, Event, TicketType, Category
from tickets.models import Order, Ticket
from .models import KYCDocument, Payout
from .forms import EventForm, TicketTypeFormSet, OrganizerProfileForm


# ─── Decorator ───────────────────────────────────────────────

def organizer_required(view_func):
    @login_required
    def wrapper(request, *args, **kwargs):
        try:
            profile = request.user.organizer_profile
            if profile.status != 'approved':
                return render(request, 'organizer/pending.html', {'profile': profile})
        except OrganizerProfile.DoesNotExist:
            return redirect('organizer:setup')
        return view_func(request, *args, **kwargs)
    return wrapper


# ─── Setup ───────────────────────────────────────────────────

@login_required
def setup(request):
    if hasattr(request.user, 'organizer_profile'):
        return redirect('organizer:dashboard')
    if request.method == 'POST':
        form = OrganizerProfileForm(request.POST, request.FILES)
        if form.is_valid():
            profile = form.save(commit=False)
            profile.user = request.user
            profile.save()
            request.user.role = 'organizer'
            request.user.save()
            messages.success(request, 'Dossier soumis ! Validation sous 24h.')
            return redirect('organizer:dashboard')
    else:
        form = OrganizerProfileForm()
    return render(request, 'organizer/setup.html', {'form': form})


# ─── Dashboard ───────────────────────────────────────────────

@organizer_required
def dashboard(request):
    org = request.user.organizer_profile
    events = Event.objects.filter(organizer=org)
    active_events = events.filter(status='published')
    orders = Order.objects.filter(event__organizer=org, status='confirmed')

    stats = {
        'total_revenue': float(orders.aggregate(t=Sum('subtotal'))['t'] or 0),
        'net_revenue': float(orders.aggregate(t=Sum('subtotal'))['t'] or 0),
        'tickets_sold': Ticket.objects.filter(order__event__organizer=org, status__in=['valid','used']).aggregate(t=Sum('quantity'))['t'] or 0,
        'total_events': events.count(),
        'active_events': active_events.count(),
        'pending_orders': orders.filter(created_at__gte=timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)).count(),
    }

    from datetime import timedelta, date
    today = date.today()
    sales_data = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        day_orders = orders.filter(created_at__date=d)
        sales_data.append({
            'day': d.strftime('%a'),
            'count': day_orders.count(),
            'revenue': float(day_orders.aggregate(t=Sum('total'))['t'] or 0),
        })

    context = {
        'org': org,
        'events': active_events[:5],
        'stats': stats,
        'sales_data': sales_data,
        'recent_orders': orders.order_by('-created_at')[:8],
    }
    return render(request, 'organizer/dashboard.html', context)


# ─── Events CRUD ─────────────────────────────────────────────

@organizer_required
def event_create(request):
    org = request.user.organizer_profile
    if request.method == 'POST':
        form = EventForm(request.POST, request.FILES)
        formset = TicketTypeFormSet(request.POST, prefix='tickets')
        if form.is_valid() and formset.is_valid():
            event = form.save(commit=False)
            event.organizer = org
            event.save()
            # Save ticket types
            instances = formset.save(commit=False)
            for idx, tt in enumerate(instances):
                tt.event = event
                tt.position = idx
                tt.save()
            for tt in formset.deleted_objects:
                tt.delete()
            messages.success(request, f'Événement "{event.title}" créé !')
            return redirect('organizer:event_detail', pk=event.pk)
        else:
            messages.error(request, 'Veuillez corriger les erreurs ci-dessous.')
    else:
        form = EventForm()
        formset = TicketTypeFormSet(prefix='tickets')
    return render(request, 'organizer/event_form.html', {
        'form': form,
        'formset': formset,
        'title': 'Créer un événement',
        'is_create': True,
    })


@organizer_required
def event_edit(request, pk):
    org = request.user.organizer_profile
    event = get_object_or_404(Event, pk=pk, organizer=org)
    if request.method == 'POST':
        form = EventForm(request.POST, request.FILES, instance=event)
        formset = TicketTypeFormSet(request.POST, instance=event, prefix='tickets')
        if form.is_valid() and formset.is_valid():
            form.save()
            instances = formset.save(commit=False)
            for idx, tt in enumerate(instances):
                tt.event = event
                tt.position = idx
                tt.save()
            for tt in formset.deleted_objects:
                tt.delete()
            messages.success(request, 'Événement mis à jour !')
            return redirect('organizer:event_detail', pk=event.pk)
    else:
        form = EventForm(instance=event)
        formset = TicketTypeFormSet(instance=event, prefix='tickets')
    return render(request, 'organizer/event_form.html', {
        'form': form,
        'formset': formset,
        'event': event,
        'title': f'Modifier — {event.title}',
        'is_create': False,
    })


@organizer_required
def event_list(request):
    org = request.user.organizer_profile
    status_filter = request.GET.get('status', '')
    events = Event.objects.filter(organizer=org).order_by('-created_at')
    if status_filter:
        events = events.filter(status=status_filter)
    return render(request, 'organizer/event_list.html', {
        'events': events,
        'active_status': status_filter,
    })


@organizer_required
def event_detail(request, pk):
    org = request.user.organizer_profile
    event = get_object_or_404(Event, pk=pk, organizer=org)
    orders = Order.objects.filter(event=event, status='confirmed').order_by('-created_at')
    ticket_types = event.ticket_types.all().order_by('position')
    stats = {
        'revenue': float(orders.aggregate(t=Sum('subtotal'))['t'] or 0),
        'tickets_sold': event.tickets_sold,
        'fill_rate': event.fill_rate,
        'orders_count': orders.count(),
    }
    return render(request, 'organizer/event_detail.html', {
        'event': event,
        'orders': orders[:20],
        'ticket_types': ticket_types,
        'stats': stats,
    })


@organizer_required
def event_publish(request, pk):
    org = request.user.organizer_profile
    event = get_object_or_404(Event, pk=pk, organizer=org)
    if event.ticket_types.filter(is_active=True).count() == 0:
        messages.error(request, 'Ajoutez au moins un type de billet avant de publier.')
        return redirect('organizer:event_detail', pk=pk)
    event.status = 'published'
    event.save()
    messages.success(request, f'"{event.title}" est maintenant publié !')
    return redirect('organizer:event_detail', pk=pk)


@organizer_required
def event_unpublish(request, pk):
    org = request.user.organizer_profile
    event = get_object_or_404(Event, pk=pk, organizer=org)
    event.status = 'draft'
    event.save()
    messages.info(request, 'Événement remis en brouillon.')
    return redirect('organizer:event_detail', pk=pk)


@organizer_required
def event_cancel(request, pk):
    org = request.user.organizer_profile
    event = get_object_or_404(Event, pk=pk, organizer=org)
    if request.method == 'POST':
        event.status = 'cancelled'
        event.save()
        # Notify ticket holders
        try:
            from notifications.utils import send_event_cancellation
            send_event_cancellation(event)
        except Exception:
            pass
        messages.warning(request, f'"{event.title}" annulé. Remboursements en cours.')
        return redirect('organizer:event_list')
    return render(request, 'organizer/event_cancel.html', {'event': event})


# ─── Ticket Types (AJAX) ─────────────────────────────────────

@organizer_required
def add_ticket_type(request, event_pk):
    org = request.user.organizer_profile
    event = get_object_or_404(Event, pk=event_pk, organizer=org)
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        tt_type = request.POST.get('type', 'standard')
        price = float(request.POST.get('price', 0))
        quantity = int(request.POST.get('quantity', 100))
        description = request.POST.get('description', '')
        max_per = int(request.POST.get('max_per_order', 10))
        if name:
            tt = TicketType.objects.create(
                event=event, name=name, type=tt_type,
                price=price, quantity=quantity,
                description=description,
                max_per_order=max_per,
                is_active=True,
                position=event.ticket_types.count(),
            )
            messages.success(request, f'Type "{name}" ajouté !')
    return redirect('organizer:event_detail', pk=event_pk)


@organizer_required
def delete_ticket_type(request, event_pk, tt_pk):
    org = request.user.organizer_profile
    event = get_object_or_404(Event, pk=event_pk, organizer=org)
    tt = get_object_or_404(TicketType, pk=tt_pk, event=event)
    if tt.sold == 0:
        tt.delete()
        messages.success(request, 'Type de billet supprimé.')
    else:
        tt.is_active = False
        tt.save()
        messages.info(request, f'Type désactivé (déjà {tt.sold} billets vendus).')
    return redirect('organizer:event_detail', pk=event_pk)


# ─── Organizer profile ───────────────────────────────────────

@organizer_required
def my_profile(request):
    org = request.user.organizer_profile
    if request.method == 'POST':
        form = OrganizerProfileForm(request.POST, request.FILES, instance=org)
        if form.is_valid():
            form.save()
            messages.success(request, 'Profil organisateur mis à jour !')
            return redirect('organizer:my_profile')
    else:
        form = OrganizerProfileForm(instance=org)
    return render(request, 'organizer/profile.html', {'form': form, 'org': org})


# ─── Scanner agents ──────────────────────────────────────────

@organizer_required
def scanner_agents(request):
    org = request.user.organizer_profile
    events = Event.objects.filter(organizer=org, status='published')
    from accounts.models import User
    agents = User.objects.filter(role='scanner')
    return render(request, 'organizer/scanner_agents.html', {
        'events': events,
        'agents': agents,
    })


# ─── Financial overview ──────────────────────────────────────

@organizer_required
def finances(request):
    org = request.user.organizer_profile
    orders = Order.objects.filter(event__organizer=org, status='confirmed')
    payouts = Payout.objects.filter(organizer=org).order_by('-created_at')
    total_gross = float(orders.aggregate(t=Sum('subtotal'))['t'] or 0)
    commission = total_gross * float(org.commission_rate) / 100
    net = total_gross - commission
    paid = float(payouts.filter(status='processed').aggregate(t=Sum('amount'))['t'] or 0)
    return render(request, 'organizer/finances.html', {
        'org': org,
        'orders': orders.order_by('-created_at')[:20],
        'payouts': payouts[:10],
        'stats': {
            'gross': total_gross,
            'commission': commission,
            'net': net,
            'paid': paid,
            'pending': net - paid,
        }
    })
