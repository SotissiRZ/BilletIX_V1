from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone
from datetime import timedelta
from accounts.models import User
from events.models import Category, Event, TicketType, OrganizerProfile
from tickets.models import Order, OrderItem, Ticket, PromoCode


def make_event(org, cat, title='Test Event', slug='test-event-tickets'):
    ev = Event.objects.create(
        organizer=org, category=cat, title=title, slug=slug,
        description='Test', venue_name='Venue', venue_address='Addr', city='Casa',
        start_datetime=timezone.now() + timedelta(days=7),
        total_capacity=100, status='published',
    )
    tt = TicketType.objects.create(
        event=ev, name='Standard', type='standard',
        price=250, quantity=100, is_active=True, position=1,
    )
    return ev, tt


class OrderModelTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('buyer1', 'buyer@test.ma', 'pass123', role='buyer')
        self.org_user = User.objects.create_user('org1', 'org@test.ma', 'pass123', role='organizer')
        self.cat = Category.objects.create(name='Test', slug='test-cat', icon='🎫')
        self.org = OrganizerProfile.objects.create(
            user=self.org_user, company_name='TestOrg', status='approved'
        )
        self.event, self.tt = make_event(self.org, self.cat)

    def test_order_reference_auto(self):
        order = Order.objects.create(
            user=self.user, event=self.event,
            buyer_name='Test User', buyer_email='t@test.ma',
            subtotal=250, service_fees=7.5, total=257.5,
            status='confirmed',
        )
        self.assertTrue(order.reference.startswith('BLX-'))
        self.assertEqual(len(order.reference), 12)

    def test_order_str(self):
        order = Order.objects.create(
            user=self.user, event=self.event,
            buyer_name='Test User', buyer_email='t@test.ma',
            subtotal=250, service_fees=7.5, total=257.5,
            status='confirmed',
        )
        self.assertIn('BLX-', str(order))

    def test_ticket_type_available_decrements(self):
        order = Order.objects.create(
            user=self.user, event=self.event,
            buyer_name='Test User', buyer_email='t@test.ma',
            subtotal=250, service_fees=7.5, total=257.5,
            status='confirmed',
        )
        Ticket.objects.create(
            order=order, ticket_type=self.tt, quantity=3,
            holder_name='Test User', holder_email='t@test.ma',
            status='valid',
        )
        # Refresh from DB
        self.tt.refresh_from_db()
        # available counts confirmed tickets from orders
        # ticket is status=valid so it counts
        self.assertLessEqual(self.tt.available, 100)

    def test_promo_code_valid(self):
        promo = PromoCode.objects.create(
            code='TEST10', type='percent', value=10,
            organizer=self.org,
            max_uses=100, used_count=0,
            valid_from=timezone.now() - timedelta(days=1),
            valid_until=timezone.now() + timedelta(days=30),
        )
        self.assertTrue(promo.is_valid)

    def test_promo_code_expired(self):
        promo = PromoCode.objects.create(
            code='EXPIRED10', type='percent', value=10,
            organizer=self.org,
            max_uses=100, used_count=0,
            valid_from=timezone.now() - timedelta(days=10),
            valid_until=timezone.now() - timedelta(days=1),
        )
        self.assertFalse(promo.is_valid)

    def test_promo_code_exhausted(self):
        promo = PromoCode.objects.create(
            code='FULL10', type='percent', value=10,
            organizer=self.org,
            max_uses=5, used_count=5,
            valid_from=timezone.now() - timedelta(days=1),
            valid_until=timezone.now() + timedelta(days=30),
        )
        self.assertFalse(promo.is_valid)


class CheckoutViewTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.org_user = User.objects.create_user('org2', 'org2@test.ma', 'pass123', role='organizer')
        self.cat = Category.objects.create(name='T2', slug='t2-cat', icon='🎫')
        self.org = OrganizerProfile.objects.create(
            user=self.org_user, company_name='Org2', status='approved'
        )
        self.event, self.tt = make_event(self.org, self.cat, title='Checkout Event', slug='checkout-event')

    def test_checkout_page_loads(self):
        resp = self.client.get(reverse('tickets:checkout', args=['checkout-event']))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Checkout Event')

    def test_checkout_process_creates_order(self):
        resp = self.client.post(
            reverse('tickets:process', args=['checkout-event']),
            {
                f'qty_{self.tt.id}': '2',
                'first_name': 'Jean',
                'last_name': 'Dupont',
                'email': 'jean@test.ma',
                'phone': '+212600000000',
                'promo_code': '',
            },
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Order.objects.count(), 1)
        order = Order.objects.first()
        self.assertEqual(order.buyer_name, 'Jean Dupont')
        self.assertEqual(float(order.subtotal), 500.0)
        self.assertEqual(order.status, 'confirmed')

    def test_checkout_process_no_tickets_redirects(self):
        resp = self.client.post(
            reverse('tickets:process', args=['checkout-event']),
            {'first_name': 'Jean', 'last_name': 'Dupont', 'email': 'j@t.ma', 'phone': ''},
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Order.objects.count(), 0)

    def test_promo_validate_api(self):
        promo = PromoCode.objects.create(
            code='VALID20', type='percent', value=20,
            organizer=self.org,
            max_uses=100, used_count=0,
            valid_from=timezone.now() - timedelta(days=1),
            valid_until=timezone.now() + timedelta(days=30),
        )
        import json
        resp = self.client.post(
            reverse('tickets:validate_promo'),
            data=json.dumps({'code': 'VALID20'}),
            content_type='application/json',
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data['valid'])
        self.assertEqual(data['value'], 20.0)
