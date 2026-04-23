from rest_framework import viewsets, generics, status, permissions, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from django.db.models import Q, Sum
from django.utils import timezone
from django.shortcuts import get_object_or_404

from events.models import Event, Category, TicketType, OrganizerProfile
from tickets.models import Order, OrderItem, Ticket, PromoCode
from accounts.models import User
from scanner.models import ScanLog

from .serializers import (
    EventListSerializer, EventDetailSerializer, CategorySerializer,
    TicketTypeSerializer, OrderSerializer, CreateOrderSerializer,
    TicketSerializer, UserSerializer,
)


class IsOrganizerOrAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role in ('organizer', 'admin')


class EventViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Event.objects.filter(status='published').select_related('category', 'organizer')
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['title', 'venue_name', 'city']
    ordering = ['start_datetime']
    lookup_field = 'slug'

    def get_serializer_class(self):
        return EventDetailSerializer if self.action == 'retrieve' else EventListSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        p = self.request.query_params
        if p.get('category'): qs = qs.filter(category__slug=p['category'])
        if p.get('city'): qs = qs.filter(city__icontains=p['city'])
        if p.get('featured'): qs = qs.filter(is_featured=True)
        if p.get('date_from'): qs = qs.filter(start_datetime__gte=p['date_from'])
        if p.get('date_to'): qs = qs.filter(start_datetime__lte=p['date_to'])
        return qs

    @action(detail=False, methods=['get'])
    def featured(self, request):
        return Response(EventListSerializer(self.get_queryset().filter(is_featured=True)[:6], many=True, context={'request': request}).data)

    @action(detail=False, methods=['get'])
    def upcoming(self, request):
        return Response(EventListSerializer(self.get_queryset().filter(start_datetime__gte=timezone.now())[:8], many=True, context={'request': request}).data)

    @action(detail=True, methods=['get'])
    def ticket_types(self, request, slug=None):
        return Response(TicketTypeSerializer(self.get_object().ticket_types.filter(is_active=True), many=True).data)

    @action(detail=True, methods=['get'])
    def similar(self, request, slug=None):
        event = self.get_object()
        return Response(EventListSerializer(Event.objects.filter(status='published', category=event.category).exclude(pk=event.pk)[:3], many=True, context={'request': request}).data)


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Category.objects.all().order_by('name')
    serializer_class = CategorySerializer
    lookup_field = 'slug'
    pagination_class = None  # Small dataset, no pagination needed


class OrderViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = OrderSerializer
    http_method_names = ['get', 'post', 'head', 'options']

    def get_queryset(self):
        u = self.request.user
        qs = Order.objects.all() if u.role == 'admin' else Order.objects.filter(user=u)
        return qs.select_related('event').prefetch_related('items', 'tickets')

    def create(self, request):
        s = CreateOrderSerializer(data=request.data)
        if not s.is_valid():
            return Response(s.errors, status=400)
        data = s.validated_data
        order_items, subtotal = [], 0
        for item in data['items']:
            try:
                tt = TicketType.objects.get(id=item['ticket_type_id'], is_active=True)
            except TicketType.DoesNotExist:
                return Response({'error': f"Type {item['ticket_type_id']} introuvable."}, status=400)
            qty = item['quantity']
            if qty > tt.available:
                return Response({'error': f"Stock insuffisant pour '{tt.name}'."}, status=400)
            order_items.append({'tt': tt, 'qty': qty, 'price': tt.price})
            subtotal += qty * tt.price

        discount = 0
        promo_str = data.get('promo_code', '').strip().upper()
        if promo_str:
            try:
                promo = PromoCode.objects.get(code=promo_str, is_active=True)
                if promo.is_valid:
                    discount = float(subtotal) * float(promo.value) / 100 if promo.type == 'percent' else min(float(promo.value), float(subtotal))
                    promo.used_count += 1; promo.save()
            except PromoCode.DoesNotExist:
                return Response({'error': 'Code promo invalide.'}, status=400)

        fees = round(float(subtotal - discount) * 0.03, 2)
        total = float(subtotal) - float(discount) + fees
        event = order_items[0]['tt'].event

        order = Order.objects.create(
            user=request.user, event=event,
            buyer_name=data['buyer_name'], buyer_email=data['buyer_email'],
            buyer_phone=data.get('buyer_phone', ''), promo_code=promo_str,
            subtotal=subtotal, discount=discount, service_fees=fees, total=total,
            status='confirmed', confirmed_at=timezone.now(),
        )
        for item in order_items:
            OrderItem.objects.create(order=order, ticket_type=item['tt'], quantity=item['qty'], unit_price=item['price'])
            t = Ticket(order=order, ticket_type=item['tt'], quantity=item['qty'], holder_name=data['buyer_name'], holder_email=data['buyer_email'])
            try: t.generate_qr()
            except: pass
            t.save()

        return Response(OrderSerializer(order, context={'request': request}).data, status=201)


class MyTicketsView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = TicketSerializer
    def get_queryset(self):
        return Ticket.objects.filter(order__user=self.request.user).select_related('ticket_type', 'ticket_type__event', 'order')


class ValidatePromoView(APIView):
    def post(self, request):
        code = request.data.get('code', '').strip().upper()
        if not code:
            return Response({'valid': False, 'message': 'Code manquant.'})
        try:
            promo = PromoCode.objects.get(code=code, is_active=True)
            if not promo.is_valid:
                return Response({'valid': False, 'message': 'Code expiré ou épuisé.'})
            return Response({'valid': True, 'type': promo.type, 'value': float(promo.value), 'message': f"Réduction de {promo.value}{'%' if promo.type=='percent' else ' MAD'} !"})
        except PromoCode.DoesNotExist:
            return Response({'valid': False, 'message': 'Code introuvable.'})


class ScanTicketView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def post(self, request):
        qr_data = request.data.get('qr_data', '').strip()
        event_slug = request.data.get('event_slug', '')
        gate = request.data.get('gate', 'A')
        if not qr_data or not event_slug:
            return Response({'result': 'error', 'message': 'Données manquantes.'}, status=400)
        event = get_object_or_404(Event, slug=event_slug)
        try:
            parts = qr_data.split(':')
            if len(parts) < 2 or parts[0] != 'BILLETIX': raise ValueError()
            ticket = Ticket.objects.select_related('ticket_type', 'order').get(id=parts[1])
        except Exception:
            ScanLog.objects.create(ticket_id=qr_data[:100], event=event, scanned_by=request.user, result='invalid', gate=gate)
            return Response({'result': 'invalid', 'message': 'Billet introuvable ou invalide.'})
        if ticket.status == 'used':
            ScanLog.objects.create(ticket_id=str(ticket.id), event=event, scanned_by=request.user, result='already_used', gate=gate)
            return Response({'result': 'already_used', 'message': 'Billet déjà scanné !', 'scanned_at': ticket.scanned_at.strftime('%H:%M') if ticket.scanned_at else '?', 'holder_name': ticket.holder_name})
        if ticket.status in ('cancelled', 'refunded'):
            ScanLog.objects.create(ticket_id=str(ticket.id), event=event, scanned_by=request.user, result='cancelled', gate=gate)
            return Response({'result': 'invalid', 'message': 'Billet annulé ou remboursé.'})
        ticket.status = 'used'; ticket.scanned_at = timezone.now(); ticket.scanned_by = request.user
        ticket.save(update_fields=['status', 'scanned_at', 'scanned_by'])
        ScanLog.objects.create(ticket_id=str(ticket.id), event=event, scanned_by=request.user, result='valid', gate=gate)
        return Response({'result': 'valid', 'message': 'Billet valide ✓', 'holder_name': ticket.holder_name, 'ticket_type': ticket.ticket_type.name, 'reference': ticket.order.reference, 'gate': gate})


class ScanStatsView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def get(self, request, event_slug):
        event = get_object_or_404(Event, slug=event_slug)
        logs = ScanLog.objects.filter(event=event)
        recent = logs.order_by('-scanned_at')[:10]
        return Response({'valid': logs.filter(result='valid').count(), 'invalid': logs.filter(result='invalid').count(), 'already_used': logs.filter(result='already_used').count(), 'capacity': event.total_capacity, 'fill_rate': event.fill_rate, 'recent': [{'ticket_id': l.ticket_id, 'result': l.result, 'gate': l.gate, 'scanned_at': l.scanned_at.strftime('%H:%M:%S')} for l in recent]})


class MeView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def get(self, request):
        return Response(UserSerializer(request.user).data)
    def patch(self, request):
        s = UserSerializer(request.user, data=request.data, partial=True)
        return Response(s.data if s.is_valid() and s.save() else s.errors, status=200 if s.is_valid() else 400)


class PlatformStatsView(APIView):
    def get(self, request):
        cities = list(Event.objects.filter(status='published').values_list('city', flat=True).distinct().order_by('city'))
        return Response({'total_events': Event.objects.filter(status='published').count(), 'total_tickets_sold': Ticket.objects.filter(status__in=['valid','used']).count(), 'total_organizers': OrganizerProfile.objects.filter(status='approved').count(), 'categories_count': Category.objects.count(), 'cities': cities})


class OrganizerDashboardView(APIView):
    permission_classes = [IsOrganizerOrAdmin]
    def get(self, request):
        try: org = request.user.organizer_profile
        except OrganizerProfile.DoesNotExist: return Response({'error': 'Profil introuvable.'}, status=404)
        from datetime import timedelta, date
        orders = Order.objects.filter(event__organizer=org, status='confirmed')
        today = date.today()
        sales_7d = [{'date': (today-timedelta(days=i)).isoformat(), 'day': (today-timedelta(days=i)).strftime('%a'), 'orders': orders.filter(created_at__date=today-timedelta(days=i)).count(), 'revenue': float(orders.filter(created_at__date=today-timedelta(days=i)).aggregate(t=Sum('total'))['t'] or 0)} for i in range(6,-1,-1)]
        return Response({'organizer': {'id': org.id, 'company_name': org.company_name, 'commission_rate': float(org.commission_rate)}, 'stats': {'total_revenue': float(orders.aggregate(t=Sum('subtotal'))['t'] or 0), 'total_orders': orders.count(), 'active_events': org.events.filter(status='published').count()}, 'sales_7d': sales_7d})


# Fix ValidatePromoView to be public
class ValidatePromoViewPublic(ValidatePromoView):
    permission_classes = [permissions.AllowAny]


def api_docs(request):
    from django.shortcuts import render
    return render(request, 'api/docs.html')
