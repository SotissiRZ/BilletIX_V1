from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from tickets.models import Ticket
from events.models import Event
from .models import ScanLog
import json
import asyncio


def broadcast_scan(event_slug, result_data, stats_data):
    """Broadcast scan event via WebSocket channel layer."""
    try:
        from channels.layers import get_channel_layer
        from asgiref.sync import async_to_sync
        layer = get_channel_layer()
        group = f'scanner_{event_slug}'
        async_to_sync(layer.group_send)(group, {'type': 'scan_event', **result_data})
        async_to_sync(layer.group_send)(group, {'type': 'stats_broadcast', **stats_data})
    except Exception:
        pass  # Graceful degradation if channels not available


@login_required
def scanner_app(request, event_slug):
    event = get_object_or_404(Event, slug=event_slug, status='published')
    logs = ScanLog.objects.filter(event=event)
    scan_stats = {
        'total_scanned': logs.filter(result='valid').count(),
        'total_capacity': event.total_capacity,
        'invalid_attempts': logs.filter(result__in=['invalid', 'already_used']).count(),
        'fill_rate': event.fill_rate,
    }
    recent_scans = logs.order_by('-scanned_at')[:10]
    return render(request, 'scanner/app.html', {
        'event': event,
        'stats': scan_stats,
        'recent_scans': recent_scans,
    })


@csrf_exempt
@login_required
def scan_ticket(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)

    data = json.loads(request.body)
    qr_data = data.get('qr_data', '').strip()
    event_slug = data.get('event_slug', '')
    gate = data.get('gate', 'A')

    event = get_object_or_404(Event, slug=event_slug)

    # Parse QR
    try:
        parts = qr_data.split(':')
        if len(parts) < 2 or parts[0] != 'BILLETIX':
            raise ValueError()
        ticket = Ticket.objects.select_related('ticket_type', 'order').get(id=parts[1])
    except Exception:
        ScanLog.objects.create(
            ticket_id=qr_data[:100], event=event,
            scanned_by=request.user, result='invalid', gate=gate
        )
        _broadcast_stats(event, event_slug, 'invalid', gate, {})
        return JsonResponse({'result': 'invalid', 'message': 'Billet introuvable ou invalide.'})

    # Already used
    if ticket.status == 'used':
        ScanLog.objects.create(
            ticket_id=str(ticket.id), event=event,
            scanned_by=request.user, result='already_used', gate=gate
        )
        _broadcast_stats(event, event_slug, 'already_used', gate, {
            'holder_name': ticket.holder_name,
            'ticket_type': ticket.ticket_type.name,
        })
        return JsonResponse({
            'result': 'already_used',
            'message': 'Billet déjà scanné !',
            'scanned_at': ticket.scanned_at.strftime('%H:%M') if ticket.scanned_at else '?',
            'holder_name': ticket.holder_name,
        })

    # Cancelled/refunded
    if ticket.status in ('cancelled', 'refunded'):
        ScanLog.objects.create(
            ticket_id=str(ticket.id), event=event,
            scanned_by=request.user, result='cancelled', gate=gate
        )
        _broadcast_stats(event, event_slug, 'invalid', gate, {})
        return JsonResponse({'result': 'invalid', 'message': 'Billet annulé ou remboursé.'})

    # Valid — mark as used
    ticket.status = 'used'
    ticket.scanned_at = timezone.now()
    ticket.scanned_by = request.user
    ticket.save(update_fields=['status', 'scanned_at', 'scanned_by'])

    ScanLog.objects.create(
        ticket_id=str(ticket.id), event=event,
        scanned_by=request.user, result='valid', gate=gate
    )

    result_data = {
        'result': 'valid',
        'holder_name': ticket.holder_name,
        'ticket_type': ticket.ticket_type.name,
        'reference': ticket.order.reference,
        'gate': gate,
        'timestamp': timezone.now().isoformat(),
    }
    _broadcast_stats(event, event_slug, 'valid', gate, result_data)

    return JsonResponse({
        **result_data,
        'message': 'Billet valide ✓',
        'scanned_at': ticket.scanned_at.strftime('%H:%M'),
    })


def _broadcast_stats(event, event_slug, result_type, gate, extra):
    """Build stats and broadcast via WebSocket."""
    logs = ScanLog.objects.filter(event=event)
    stats = {
        'valid': logs.filter(result='valid').count(),
        'invalid': logs.filter(result='invalid').count(),
        'already_used': logs.filter(result='already_used').count(),
        'capacity': event.total_capacity,
        'fill_rate': event.fill_rate,
    }
    broadcast_scan(
        event_slug,
        {'result': result_type, 'gate': gate, 'timestamp': timezone.now().isoformat(), **extra},
        stats
    )


@login_required
def scan_stats(request, event_slug):
    event = get_object_or_404(Event, slug=event_slug)
    logs = ScanLog.objects.filter(event=event)
    recent = logs.order_by('-scanned_at')[:20]
    return JsonResponse({
        'valid': logs.filter(result='valid').count(),
        'invalid': logs.filter(result='invalid').count(),
        'already_used': logs.filter(result='already_used').count(),
        'capacity': event.total_capacity,
        'fill_rate': event.fill_rate,
        'recent': [{
            'ticket_id': l.ticket_id,
            'result': l.result,
            'gate': l.gate,
            'scanned_at': l.scanned_at.strftime('%H:%M:%S'),
            'agent': l.scanned_by.get_full_name() if l.scanned_by else '—',
        } for l in recent],
    })
