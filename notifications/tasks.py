"""
Celery async tasks for BilletiX notifications and scheduled jobs.
Run with: celery -A billetix worker -l info
Schedule with: celery -A billetix beat -l info
"""
from celery import shared_task
from django.utils import timezone
from django.core.mail import send_mail
from django.conf import settings


@shared_task(bind=True, max_retries=3)
def send_order_confirmation_email(self, order_id):
    """Send confirmation email after successful order."""
    try:
        from tickets.models import Order
        order = Order.objects.select_related('event', 'user').get(pk=order_id)
        subject = f"✓ BilletiX — Commande confirmée {order.reference}"
        message = f"""Bonjour {order.buyer_name},

Votre commande #{order.reference} pour « {order.event.title} » est confirmée !

📅 {order.event.start_datetime.strftime('%A %d %B %Y à %H:%M')}
📍 {order.event.venue_name}, {order.event.city}
💳 Total payé : {order.total} MAD

Vos billets QR sont disponibles sur : https://billetix.ma/tickets/my-tickets/

— L'équipe BilletiX"""
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[order.buyer_email],
            fail_silently=False,
        )
        # Create in-app notification
        if order.user:
            from notifications.utils import create_notification
            create_notification(
                user=order.user,
                type='order_confirmed',
                title=f'Commande {order.reference} confirmée !',
                message=f'Vos billets pour {order.event.title} sont prêts.',
                action_url=f'/tickets/confirmation/{order.pk}/',
            )
    except Exception as exc:
        raise self.retry(exc=exc, countdown=60)


@shared_task(bind=True, max_retries=2)
def send_event_reminder_emails(self, hours_before=24):
    """Send reminder emails to ticket holders before their event."""
    try:
        from tickets.models import Ticket
        reminder_time = timezone.now() + timezone.timedelta(hours=hours_before)
        window_start = reminder_time - timezone.timedelta(minutes=30)
        window_end = reminder_time + timezone.timedelta(minutes=30)

        tickets = Ticket.objects.filter(
            status='valid',
            ticket_type__event__start_datetime__range=(window_start, window_end),
            ticket_type__event__status='published',
        ).select_related('ticket_type__event', 'order')

        sent = 0
        for ticket in tickets:
            event = ticket.ticket_type.event
            send_mail(
                subject=f"⏰ Rappel — {event.title} dans {hours_before}h !",
                message=f"""Bonjour {ticket.holder_name},

Votre événement approche !

🎫 {event.title}
📅 Demain — {event.start_datetime.strftime('%H:%M')}
📍 {event.venue_name}, {event.city}

Pensez à télécharger votre billet QR avant d'arriver.

Bonne soirée !
— BilletiX""",
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[ticket.holder_email],
                fail_silently=True,
            )
            sent += 1
        return f"Reminders sent: {sent}"
    except Exception as exc:
        raise self.retry(exc=exc, countdown=120)


@shared_task
def generate_daily_revenue_report():
    """Generate cached daily revenue report (run at midnight)."""
    from analytics.models import RevenueReport
    from tickets.models import Order, Ticket
    from accounts.models import User
    from events.models import Event
    from django.db.models import Sum
    import datetime

    yesterday = (timezone.now() - timezone.timedelta(days=1)).date()
    orders = Order.objects.filter(status='confirmed', created_at__date=yesterday)

    report, _ = RevenueReport.objects.update_or_create(
        date=yesterday,
        defaults={
            'gross_revenue': orders.aggregate(t=Sum('subtotal'))['t'] or 0,
            'net_revenue': orders.aggregate(t=Sum('subtotal'))['t'] or 0,
            'platform_fees': orders.aggregate(t=Sum('service_fees'))['t'] or 0,
            'orders_count': orders.count(),
            'tickets_sold': Ticket.objects.filter(
                order__created_at__date=yesterday, status__in=['valid', 'used']
            ).count(),
            'new_users': User.objects.filter(date_joined__date=yesterday).count(),
            'events_published': Event.objects.filter(
                created_at__date=yesterday, status='published'
            ).count(),
        }
    )
    return f"Report generated for {yesterday}: {report.gross_revenue} MAD"


@shared_task
def process_affiliate_payouts():
    """Calculate and mark affiliate commissions as ready for payout."""
    from affiliates.models import AffiliateConversion
    from django.db.models import Sum

    # Get all unpaid conversions older than 7 days (after refund window)
    cutoff = timezone.now() - timezone.timedelta(days=7)
    unpaid = AffiliateConversion.objects.filter(
        commission_paid=False,
        created_at__lt=cutoff,
        order__status='confirmed',
    )

    total = float(unpaid.aggregate(t=Sum('commission_amount'))['t'] or 0)
    count = unpaid.count()
    unpaid.update(commission_paid=True)
    return f"Processed {count} affiliate payouts totaling {total} MAD"


@shared_task
def cleanup_expired_promo_codes():
    """Deactivate expired promo codes."""
    from tickets.models import PromoCode
    expired = PromoCode.objects.filter(valid_until__lt=timezone.now(), is_active=True)
    count = expired.count()
    expired.update(is_active=False)
    return f"Deactivated {count} expired promo codes"
