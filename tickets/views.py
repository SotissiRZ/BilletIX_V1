from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.utils import timezone
from django.contrib import messages
from .models import Order, OrderItem, Ticket, PromoCode
from events.models import Event, TicketType
import json

def checkout(request, slug):
    event = get_object_or_404(Event, slug=slug, status='published')
    ticket_types = event.ticket_types.filter(is_active=True)
    return render(request, 'tickets/checkout.html', {'event': event, 'ticket_types': ticket_types})

def checkout_process(request, slug):
    if request.method != 'POST':
        return redirect('tickets:checkout', slug=slug)
    event = get_object_or_404(Event, slug=slug)
    data = request.POST

    order = Order(
        event=event,
        buyer_name=f"{data.get('first_name','')} {data.get('last_name','')}".strip(),
        buyer_email=data.get('email',''),
        buyer_phone=data.get('phone',''),
    )
    if request.user.is_authenticated:
        order.user = request.user

    subtotal = 0
    items_data = []
    for tt in event.ticket_types.filter(is_active=True):
        qty = int(data.get(f'qty_{tt.id}', 0))
        if qty > 0:
            items_data.append({'ticket_type': tt, 'qty': qty, 'price': tt.price})
            subtotal += qty * tt.price

    if not items_data:
        messages.error(request, 'Veuillez sélectionner au moins un billet.')
        return redirect('tickets:checkout', slug=slug)

    discount = 0
    promo_code_str = data.get('promo_code', '').strip().upper()
    if promo_code_str:
        try:
            promo = PromoCode.objects.get(code=promo_code_str)
            if promo.is_valid:
                if promo.type == 'percent':
                    discount = subtotal * promo.value / 100
                else:
                    discount = min(promo.value, subtotal)
                promo.used_count += 1
                promo.save()
                order.promo_code = promo_code_str
        except PromoCode.DoesNotExist:
            pass

    service_fees = round(float(subtotal - discount) * 0.03, 2)
    total = float(subtotal) - float(discount) + service_fees

    order.subtotal = subtotal
    order.discount = discount
    order.service_fees = service_fees
    order.total = total
    order.status = 'confirmed'
    order.confirmed_at = timezone.now()
    order.save()

    for item in items_data:
        oi = OrderItem.objects.create(
            order=order, ticket_type=item['ticket_type'],
            quantity=item['qty'], unit_price=item['price']
        )
        ticket = Ticket(
            order=order, ticket_type=item['ticket_type'],
            quantity=item['qty'], holder_name=order.buyer_name,
            holder_email=order.buyer_email
        )
        try:
            ticket.generate_qr()
        except Exception:
            pass
        ticket.save()

    return redirect('tickets:confirmation', pk=order.pk)

def confirmation(request, pk):
    order = get_object_or_404(Order, pk=pk)
    return render(request, 'tickets/confirmation.html', {'order': order})

@login_required
def my_tickets(request):
    orders = Order.objects.filter(user=request.user, status='confirmed').prefetch_related('tickets','tickets__ticket_type')
    return render(request, 'tickets/my_tickets.html', {'orders': orders})

def validate_promo(request):
    if request.method == 'POST':
        data = json.loads(request.body)
        code = data.get('code','').strip().upper()
        try:
            promo = PromoCode.objects.get(code=code)
            if promo.is_valid:
                return JsonResponse({'valid': True, 'type': promo.type, 'value': float(promo.value)})
        except PromoCode.DoesNotExist:
            pass
    return JsonResponse({'valid': False})
