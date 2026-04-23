from django.shortcuts import redirect, get_object_or_404, render
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.utils import timezone
from django.db.models import Sum
from .models import AffiliateLink, AffiliateClick, AffiliateConversion
from events.models import OrganizerProfile


def track_click(request, code):
    """Track affiliate link click and redirect to the event."""
    link = get_object_or_404(AffiliateLink, code=code, status='active')

    # Log click
    AffiliateClick.objects.create(
        link=link,
        ip_address=request.META.get('REMOTE_ADDR'),
        user_agent=request.META.get('HTTP_USER_AGENT', '')[:500],
        referrer=request.META.get('HTTP_REFERER', '')[:200],
        session_key=request.session.session_key or '',
    )
    link.clicks += 1
    link.save(update_fields=['clicks'])

    # Store in session for conversion tracking
    request.session['aff_code'] = code
    request.session['aff_expires'] = (timezone.now() + timezone.timedelta(days=30)).isoformat()

    # Redirect to event or home
    if link.event:
        return redirect('events:detail', slug=link.event.slug)
    return redirect('events:home')


def register_conversion(order, request):
    """Register a conversion if order came from an affiliate link."""
    aff_code = request.session.get('aff_code')
    if not aff_code:
        return None
    try:
        link = AffiliateLink.objects.get(code=aff_code, status='active')
        commission = float(order.subtotal) * float(link.commission_rate) / 100
        conv = AffiliateConversion.objects.create(
            link=link,
            order=order,
            order_amount=order.subtotal,
            commission_amount=commission,
        )
        link.conversions += 1
        link.total_revenue_generated = float(link.total_revenue_generated) + float(order.subtotal)
        link.total_commission_earned = float(link.total_commission_earned) + commission
        link.save(update_fields=['conversions', 'total_revenue_generated', 'total_commission_earned'])
        # Mark click as converted
        AffiliateClick.objects.filter(
            link=link, session_key=request.session.session_key, converted=False
        ).update(converted=True)
        # Clear session
        del request.session['aff_code']
        return conv
    except AffiliateLink.DoesNotExist:
        return None


@login_required
def my_affiliate_links(request):
    """Affiliate dashboard for influencers/partners."""
    links = AffiliateLink.objects.filter(affiliate=request.user).select_related('event')
    total_earned = links.aggregate(t=Sum('total_commission_earned'))['t'] or 0
    total_clicks = links.aggregate(t=Sum('clicks'))['t'] or 0
    total_conversions = links.aggregate(t=Sum('conversions'))['t'] or 0
    return render(request, 'affiliates/dashboard.html', {
        'links': links,
        'total_earned': total_earned,
        'total_clicks': total_clicks,
        'total_conversions': total_conversions,
    })


@login_required
def create_affiliate_link(request):
    """Organizer creates an affiliate link."""
    if request.method == 'POST':
        try:
            org = request.user.organizer_profile
            from events.models import Event
            event_id = request.POST.get('event_id')
            affiliate_username = request.POST.get('affiliate_username')
            from accounts.models import User
            affiliate = User.objects.get(username=affiliate_username)
            event = Event.objects.get(id=event_id, organizer=org) if event_id else None
            link = AffiliateLink.objects.create(
                organizer=org,
                event=event,
                affiliate=affiliate,
                name=request.POST.get('name', f'Lien {affiliate.username}'),
                commission_rate=float(request.POST.get('commission_rate', 5)),
            )
            return JsonResponse({
                'status': 'created',
                'code': link.code,
                'tracking_url': link.get_tracking_url(request),
            })
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=400)
    return JsonResponse({'error': 'POST required'}, status=405)


@login_required
def affiliate_stats_api(request, code):
    """JSON stats for a specific affiliate link."""
    link = get_object_or_404(AffiliateLink, code=code, affiliate=request.user)
    return JsonResponse({
        'code': link.code,
        'name': link.name,
        'clicks': link.clicks,
        'conversions': link.conversions,
        'conversion_rate': link.conversion_rate,
        'total_revenue': float(link.total_revenue_generated),
        'total_commission': float(link.total_commission_earned),
        'tracking_url': link.get_tracking_url(request),
    })
