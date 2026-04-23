from .models import Notification, EmailLog
from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone


def create_notification(user, type, title, message, action_url=''):
    return Notification.objects.create(
        user=user, type=type, title=title,
        message=message, action_url=action_url
    )


def send_order_confirmation(order):
    """Send email + create notification after order confirmed."""
    subject = f"BilletiX — Confirmation de commande {order.reference}"
    body = f"""Bonjour {order.buyer_name},

Votre commande {order.reference} pour "{order.event.title}" a été confirmée.

Montant total : {order.total} MAD
Date de l'événement : {order.event.start_datetime.strftime('%d %B %Y à %H:%M')}
Lieu : {order.event.venue_name}, {order.event.city}

Vos billets sont disponibles dans votre espace personnel.

— L'équipe BilletiX"""

    log = EmailLog(
        recipient=order.buyer_email,
        subject=subject,
        body_preview=body[:500],
    )
    try:
        send_mail(
            subject=subject,
            message=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[order.buyer_email],
            fail_silently=False,
        )
        log.status = 'sent'
        log.sent_at = timezone.now()
    except Exception as e:
        log.status = 'failed'
        log.error_message = str(e)
    finally:
        log.save()

    if order.user:
        create_notification(
            user=order.user,
            type='order_confirmed',
            title=f'Commande {order.reference} confirmée !',
            message=f'Vos billets pour {order.event.title} sont prêts.',
            action_url=f'/tickets/confirmation/{order.pk}/',
        )


def send_event_reminder(ticket, hours_before=24):
    """Send reminder notification before event."""
    if ticket.order.user:
        create_notification(
            user=ticket.order.user,
            type='event_reminder',
            title=f"Rappel : {ticket.ticket_type.event.title} dans {hours_before}h",
            message=f"N'oubliez pas votre événement demain ! Présentez votre QR code à l'entrée.",
            action_url=f'/tickets/my-tickets/',
        )


def send_event_cancellation(event):
    """Notify all ticket holders of event cancellation."""
    from tickets.models import Ticket
    tickets = Ticket.objects.filter(
        ticket_type__event=event, status='valid'
    ).select_related('order__user')

    for ticket in tickets:
        if ticket.order.user:
            create_notification(
                user=ticket.order.user,
                type='event_cancelled',
                title=f"Événement annulé : {event.title}",
                message="L'événement a été annulé. Votre remboursement sera traité sous 24h.",
                action_url='/tickets/my-tickets/',
            )
        # Also send email
        send_mail(
            subject=f"Événement annulé — {event.title}",
            message=f"Bonjour,\n\nNous vous informons que l'événement '{event.title}' a été annulé.\nVotre remboursement sera effectué sous 24-48h.\n\n— BilletiX",
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[ticket.holder_email],
            fail_silently=True,
        )
