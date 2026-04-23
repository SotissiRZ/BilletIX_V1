from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.contrib import messages
from django.utils import timezone
from .models import SupportTicket, SupportMessage, FAQ


def help_center(request):
    """Public help center with FAQ."""
    faqs = FAQ.objects.filter(is_published=True).order_by('category', 'position')
    categories = {}
    for faq in faqs:
        cat = faq.get_category_display()
        categories.setdefault(cat, []).append(faq)
    return render(request, 'support/help_center.html', {'faq_categories': categories})


def faq_detail(request, pk):
    faq = get_object_or_404(FAQ, pk=pk, is_published=True)
    faq.views += 1
    faq.save(update_fields=['views'])
    return render(request, 'support/faq_detail.html', {'faq': faq})


def faq_helpful(request, pk):
    """AJAX endpoint: mark FAQ as helpful or not."""
    faq = get_object_or_404(FAQ, pk=pk)
    vote = request.POST.get('vote')
    if vote == 'yes':
        faq.helpful_yes += 1
    elif vote == 'no':
        faq.helpful_no += 1
    faq.save(update_fields=['helpful_yes', 'helpful_no'])
    return JsonResponse({'yes': faq.helpful_yes, 'no': faq.helpful_no})


def create_ticket(request):
    """Create a support ticket (public)."""
    if request.method == 'POST':
        data = request.POST
        ticket = SupportTicket(
            name=data.get('name', ''),
            email=data.get('email', ''),
            subject=data.get('subject', ''),
            category=data.get('category', 'other'),
            message=data.get('message', ''),
        )
        if request.user.is_authenticated:
            ticket.user = request.user
            ticket.name = ticket.name or request.user.get_full_name()
            ticket.email = ticket.email or request.user.email

        # Link to order if provided
        order_ref = data.get('order_reference', '').strip()
        if order_ref:
            from tickets.models import Order
            try:
                ticket.order = Order.objects.get(reference=order_ref.upper())
            except Order.DoesNotExist:
                pass

        # Auto-set priority
        if ticket.category in ('payment', 'refund'):
            ticket.priority = 'high'

        ticket.save()
        messages.success(request, f'Ticket {ticket.reference} créé ! Nous vous répondrons sous 24h.')
        return redirect('support:ticket_detail', pk=ticket.pk)

    return render(request, 'support/create_ticket.html')


def ticket_detail(request, pk):
    ticket = get_object_or_404(SupportTicket, pk=pk)
    if request.method == 'POST' and request.POST.get('message'):
        SupportMessage.objects.create(
            ticket=ticket,
            author=request.user if request.user.is_authenticated else None,
            content=request.POST['message'],
            is_staff_reply=False,
        )
        ticket.status = 'in_progress'
        ticket.save(update_fields=['status'])
        messages.success(request, 'Message envoyé !')
        return redirect('support:ticket_detail', pk=pk)
    return render(request, 'support/ticket_detail.html', {'ticket': ticket, 'messages_list': ticket.messages.all()})


@login_required
def my_tickets(request):
    tickets = SupportTicket.objects.filter(user=request.user)
    return render(request, 'support/my_tickets.html', {'tickets': tickets})
