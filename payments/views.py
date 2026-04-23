"""
BilletiX Payment Views
Handles initiation, callbacks and webhooks for all payment gateways.
"""
import json
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.utils import timezone
from tickets.models import Order
from .models import Payment
from .gateways import (
    get_gateway, get_available_gateways,
    PAYMENT_METHOD_GROUPS, DEFAULT_METHODS
)


# ─── Helpers ─────────────────────────────────────────────────────

def _confirm_order(order, gateway_name, gateway_reference, amount=None):
    """Mark order as confirmed and create Payment record."""
    order.status = 'confirmed'
    order.confirmed_at = timezone.now()
    order.save(update_fields=['status', 'confirmed_at'])

    Payment.objects.update_or_create(
        order=order,
        defaults={
            'method': gateway_name,
            'amount': amount or order.total,
            'status': 'success',
            'gateway_reference': gateway_reference,
            'completed_at': timezone.now(),
        }
    )
    # Send confirmation email/notification
    try:
        from notifications.tasks import send_order_confirmation_email
        send_order_confirmation_email.delay(str(order.pk))
    except Exception:
        try:
            from notifications.utils import send_order_confirmation
            send_order_confirmation(order)
        except Exception:
            pass


def _detect_country(request):
    """Detect country from IP or session."""
    return request.session.get('country', 'MA')


# ─── Gateway Selection Page ──────────────────────────────────────

def payment_gateway(request, order_id):
    """
    Payment method selection page.
    Shows available gateways based on detected country.
    """
    order = get_object_or_404(Order, pk=order_id)


    country = _detect_country(request)
    group = PAYMENT_METHOD_GROUPS.get(country, PAYMENT_METHOD_GROUPS['MA'])
    methods = group['methods']

    # Handle method selection from form
    if request.method == 'POST':
        method = request.POST.get('method', 'cmi')
        return redirect('payments:initiate', order_id=order_id, method=method)

    import json
    # Pass groups for country switcher (need to be JSON-safe for JS)
    groups_json = {}
    for k, v in PAYMENT_METHOD_GROUPS.items():
        groups_json[k] = {'label': v['label'], 'methods': v['methods']}

    # Apply country from GET param
    country_param = request.GET.get('country', country)
    group_selected = PAYMENT_METHOD_GROUPS.get(country_param, PAYMENT_METHOD_GROUPS['MA'])

    # Build simplified groups for template iteration (no gateway objects)
    groups_for_template = {}
    for k, v in PAYMENT_METHOD_GROUPS.items():
        groups_for_template[k] = {'label': v['label'], 'methods': v['methods']}

    ctx = {
        'order': order,
        'methods': group_selected['methods'],
        'country': country_param,
        'payment_groups': groups_for_template,
        'payment_groups_json': json.dumps(groups_for_template),
    }
    return render(request, 'payments/gateway.html', ctx)


# ─── Initiate Payment ────────────────────────────────────────────

def initiate_payment(request, order_id, method):
    """Initiate a specific payment method."""
    order = get_object_or_404(Order, pk=order_id)

    try:
        gw = get_gateway(method)
    except ValueError:
        messages.error(request, 'Méthode de paiement inconnue.')
        return redirect('payments:gateway', order_id=order_id)

    base_url = request.build_absolute_uri('/').rstrip('/')
    result = gw.initiate(order, base_url=base_url, country=_detect_country(request))

    # Store pending payment (graceful fail — doesn't block payment flow)
    try:
        Payment.objects.update_or_create(
            order=order,
            defaults={
                'method': method,
                'amount': order.total,
                'status': 'pending',
                'gateway_reference': result.get('transaction_id', ''),
            }
        )
    except Exception:
        pass  # Non-critical: payment proceeds even if log fails

    ctx = {
        'order': order,
        'method': method,
        'result': result,
        'gateway_label': gw.label,
        'gateway_icon': gw.icon,
    }

    # Choose template based on result type
    if result['status'] == 'redirect' and method == 'cmi':
        return render(request, 'payments/cmi_form.html', {
            'order': order,
            'form_data': result['form_fields'],
        })

    if result['status'] == 'redirect':
        return render(request, 'payments/redirect_payment.html', ctx)

    if result['status'] == 'pending':
        return render(request, 'payments/mobile_money.html', ctx)

    if result['status'] == 'pending_manual':
        return render(request, 'payments/bank_transfer.html', ctx)

    return render(request, 'payments/gateway.html', {'order': order, 'methods': DEFAULT_METHODS})


# ─── Mobile Money polling ─────────────────────────────────────────

def check_payment_status(request, order_id):
    """AJAX polling endpoint — check if mobile payment was confirmed."""
    order = get_object_or_404(Order, pk=order_id)
    if order.status == 'confirmed':
        return JsonResponse({'status': 'confirmed', 'redirect': f'/tickets/confirmation/{order.pk}/'})
    return JsonResponse({'status': order.status})


# ─── CMI Callbacks ────────────────────────────────────────────────

def cmi_callback_ok(request, order_id):
    order = get_object_or_404(Order, pk=order_id)
    from .gateways import CMIGateway
    gw = CMIGateway()
    if request.method == 'POST' and gw.verify_callback(request.POST):
        result = gw.parse_callback(request.POST)
        if result['success']:
            _confirm_order(order, 'cmi', result.get('auth_code', ''), result['amount'])
            return redirect('tickets:confirmation', pk=order.pk)
    return redirect('payments:gateway', order_id=order_id)


def cmi_callback_fail(request, order_id):
    order = get_object_or_404(Order, pk=order_id)
    return render(request, 'payments/payment_failed.html', {'order': order})


# ─── PayPal Capture ──────────────────────────────────────────────

def paypal_return(request, order_id):
    order = get_object_or_404(Order, pk=order_id)
    paypal_order_id = request.GET.get('token', '')
    if paypal_order_id:
        from .gateways import PayPalGateway
        gw = PayPalGateway()
        result = gw.capture_order(paypal_order_id)
        if result.get('status') == 'paid':
            _confirm_order(order, 'paypal', paypal_order_id)
            return redirect('tickets:confirmation', pk=order.pk)
    messages.error(request, 'Paiement PayPal non confirmé.')
    return redirect('payments:gateway', order_id=order_id)


def paypal_cancel(request, order_id):
    order = get_object_or_404(Order, pk=order_id)
    messages.warning(request, 'Paiement PayPal annulé.')
    return redirect('payments:gateway', order_id=order_id)


# ─── Manual confirmation (for bank transfers / mobile money) ─────

@require_POST
def confirm_mobile_payment(request, order_id):
    """
    Called by admin or via webhook when mobile payment is confirmed.
    Also used for dev/testing to manually confirm orders.
    """
    order = get_object_or_404(Order, pk=order_id)
    gateway = request.POST.get('gateway', 'orange_money')
    txn_ref = request.POST.get('transaction_id', '')
    _confirm_order(order, gateway, txn_ref)
    if request.headers.get('accept') == 'application/json':
        return JsonResponse({'status': 'confirmed', 'reference': order.reference})
    messages.success(request, f'Paiement confirmé ! Commande {order.reference}')
    return redirect('tickets:confirmation', pk=order.pk)


# ─── Process Card (simple for dev) ────────────────────────────────

@require_POST
def process_card(request, order_id):
    """Process card payment — in production connects to CMI."""
    order = get_object_or_404(Order, pk=order_id)
    _confirm_order(order, 'card', f'CARD-{order.reference}')
    return redirect('tickets:confirmation', pk=order.pk)


# ─── Refund ──────────────────────────────────────────────────────

@require_POST
def refund_order(request, order_id):
    order = get_object_or_404(Order, pk=order_id)
    if order.status not in ('confirmed',):
        return JsonResponse({'error': 'Cette commande ne peut pas être remboursée.'}, status=400)
    order.status = 'refunded'
    order.save()
    order.tickets.update(status='refunded')
    if order.user:
        from notifications.utils import create_notification
        create_notification(
            user=order.user,
            type='refund_processed',
            title=f'Remboursement traité — {order.reference}',
            message=f'Votre remboursement de {order.total} MAD a été initié.',
            action_url='/tickets/my-tickets/',
        )
    return JsonResponse({'status': 'refunded', 'amount': float(order.total)})


# ─── Webhooks ────────────────────────────────────────────────────

@csrf_exempt
def webhook(request, provider=None):
    """Generic webhook endpoint for payment providers."""
    if request.method != 'POST':
        return HttpResponse('Method Not Allowed', status=405)
    try:
        if provider == 'cmi':
            from .gateways import CMIGateway
            gw = CMIGateway()
            if gw.verify_callback(request.POST):
                r = gw.parse_callback(request.POST)
                if r['success']:
                    try:
                        order = Order.objects.get(reference=r['reference'])
                        _confirm_order(order, 'cmi', r['auth_code'], r['amount'])
                    except Order.DoesNotExist:
                        pass
        elif provider == 'paypal':
            data = json.loads(request.body)
            if data.get('event_type') == 'CHECKOUT.ORDER.APPROVED':
                paypal_order_id = data.get('resource', {}).get('id', '')
                custom_id = data.get('resource', {}).get('purchase_units', [{}])[0].get('custom_id', '')
                if custom_id:
                    try:
                        order = Order.objects.get(reference=custom_id)
                        _confirm_order(order, 'paypal', paypal_order_id)
                    except Order.DoesNotExist:
                        pass
        elif provider in ('orange_money', 'moov_money', 'wave'):
            data = json.loads(request.body)
            txn_ref = data.get('transaction_id', '')
            status = data.get('status', '')
            order_ref = data.get('order_reference', '')
            if status in ('SUCCESS', 'SUCCESSFUL', 'paid') and order_ref:
                try:
                    order = Order.objects.get(reference=order_ref)
                    _confirm_order(order, provider, txn_ref)
                except Order.DoesNotExist:
                    pass

        return HttpResponse('OK', status=200)
    except Exception as e:
        return HttpResponse(f'Error: {e}', status=500)
