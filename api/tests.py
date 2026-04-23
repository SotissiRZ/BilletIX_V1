from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from datetime import timedelta
from rest_framework.test import APIClient
from rest_framework import status
from accounts.models import User
from events.models import Category, Event, TicketType, OrganizerProfile


def setup_event():
    org_user = User.objects.create_user('api_org', 'api_org@t.ma', 'pass123', role='organizer')
    cat = Category.objects.create(name='API Test', slug='api-test', icon='🔌')
    org = OrganizerProfile.objects.create(user=org_user, company_name='APIOrg', status='approved')
    event = Event.objects.create(
        organizer=org, category=cat, title='API Event', slug='api-event',
        description='Test event for API', venue_name='Venue', venue_address='Addr',
        city='Casablanca', start_datetime=timezone.now() + timedelta(days=5),
        total_capacity=100, status='published', is_featured=True,
    )
    TicketType.objects.create(
        event=event, name='Standard', type='standard',
        price=200, quantity=100, is_active=True, position=1,
    )
    return event, org_user, org


class EventAPITest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.event, self.org_user, self.org = setup_event()

    def test_event_list(self):
        resp = self.client.get('/api/v1/events/')
        self.assertEqual(resp.status_code, 200)
        self.assertIn('results', resp.data)

    def test_event_detail(self):
        resp = self.client.get(f'/api/v1/events/api-event/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['title'], 'API Event')
        self.assertIn('ticket_types', resp.data)

    def test_event_featured(self):
        resp = self.client.get('/api/v1/events/featured/')
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(len(resp.data) >= 1)

    def test_event_upcoming(self):
        resp = self.client.get('/api/v1/events/upcoming/')
        self.assertEqual(resp.status_code, 200)

    def test_event_filter_city(self):
        resp = self.client.get('/api/v1/events/?city=Casablanca')
        self.assertEqual(resp.status_code, 200)
        for ev in resp.data['results']:
            self.assertEqual(ev['city'], 'Casablanca')

    def test_event_search(self):
        resp = self.client.get('/api/v1/events/?search=API+Event')
        self.assertEqual(resp.status_code, 200)

    def test_category_list(self):
        resp = self.client.get('/api/v1/categories/')
        self.assertEqual(resp.status_code, 200)

    def test_platform_stats(self):
        resp = self.client.get('/api/v1/stats/')
        self.assertEqual(resp.status_code, 200)
        self.assertIn('total_events', resp.data)
        self.assertIn('cities', resp.data)

    def test_order_requires_auth(self):
        resp = self.client.get('/api/v1/orders/')
        self.assertEqual(resp.status_code, 403)

    def test_me_requires_auth(self):
        resp = self.client.get('/api/v1/me/')
        self.assertEqual(resp.status_code, 403)

    def test_me_with_auth(self):
        buyer = User.objects.create_user('api_buyer', 'b@t.ma', 'pass123', role='buyer')
        self.client.force_authenticate(user=buyer)
        resp = self.client.get('/api/v1/me/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['username'], 'api_buyer')

    def test_create_order_authenticated(self):
        buyer = User.objects.create_user('api_buyer2', 'b2@t.ma', 'pass123', role='buyer')
        self.client.force_authenticate(user=buyer)
        tt = self.event.ticket_types.first()
        resp = self.client.post('/api/v1/orders/', {
            'items': [{'ticket_type_id': tt.id, 'quantity': 2}],
            'buyer_name': 'API Buyer',
            'buyer_email': 'b2@t.ma',
            'payment_method': 'card',
        }, format='json')
        self.assertEqual(resp.status_code, 201)
        self.assertIn('reference', resp.data)
        self.assertEqual(resp.data['status'], 'confirmed')

    def test_validate_promo_invalid(self):
        resp = self.client.post('/api/v1/promos/validate/', {'code': 'INVALID'}, format='json')
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(resp.data['valid'])
