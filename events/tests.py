from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone
from datetime import timedelta
from accounts.models import User
from events.models import Category, Event, TicketType, OrganizerProfile


class CategoryModelTest(TestCase):
    def setUp(self):
        self.cat = Category.objects.create(name='Concerts', slug='concerts', icon='🎵')

    def test_str(self):
        self.assertEqual(str(self.cat), 'Concerts')

    def test_event_count_empty(self):
        self.assertEqual(self.cat.events.filter(status='published').count(), 0)


class EventModelTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('orguser', 'org@test.ma', 'pass123', role='organizer')
        self.cat = Category.objects.create(name='Concert', slug='concert', icon='🎵')
        self.org = OrganizerProfile.objects.create(
            user=self.user, company_name='TestOrg', status='approved'
        )
        self.event = Event.objects.create(
            organizer=self.org, category=self.cat,
            title='Test Event', slug='test-event',
            description='Description test',
            venue_name='Salle Test', venue_address='Rue Test', city='Casablanca',
            start_datetime=timezone.now() + timedelta(days=10),
            total_capacity=100, status='published',
        )
        self.tt_std = TicketType.objects.create(
            event=self.event, name='Standard', type='standard',
            price=200, quantity=80, is_active=True, position=1,
        )
        self.tt_vip = TicketType.objects.create(
            event=self.event, name='VIP', type='vip',
            price=500, quantity=20, is_active=True, position=2,
        )

    def test_event_str(self):
        self.assertIn('Test Event', str(self.event))

    def test_min_price(self):
        self.assertEqual(self.event.min_price, 200)

    def test_fill_rate_zero(self):
        self.assertEqual(self.event.fill_rate, 0)

    def test_is_available(self):
        self.assertTrue(self.event.is_available)

    def test_ticket_type_available(self):
        self.assertEqual(self.tt_std.available, 80)
        self.assertFalse(self.tt_std.is_sold_out)

    def test_slug_auto_generation(self):
        event = Event(
            organizer=self.org, category=self.cat,
            title='Auto Slug Event', description='...',
            venue_name='V', venue_address='A', city='C',
            start_datetime=timezone.now() + timedelta(days=5),
            total_capacity=50, status='draft',
        )
        event.save()
        self.assertEqual(event.slug, 'auto-slug-event')


class EventViewTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user('orguser2', 'org2@test.ma', 'pass123', role='organizer')
        self.cat = Category.objects.create(name='Concert', slug='concert2', icon='🎵')
        self.org = OrganizerProfile.objects.create(
            user=self.user, company_name='TestOrg2', status='approved'
        )
        self.event = Event.objects.create(
            organizer=self.org, category=self.cat,
            title='Public Event', slug='public-event',
            description='A public event for testing',
            venue_name='Stade', venue_address='Av Hassan II', city='Rabat',
            start_datetime=timezone.now() + timedelta(days=5),
            total_capacity=200, status='published',
        )
        TicketType.objects.create(
            event=self.event, name='Standard', type='standard',
            price=150, quantity=200, is_active=True, position=1,
        )

    def test_home_page_ok(self):
        resp = self.client.get(reverse('events:home'))
        self.assertEqual(resp.status_code, 200)

    def test_event_list_ok(self):
        resp = self.client.get(reverse('events:list'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Public Event')

    def test_event_detail_ok(self):
        resp = self.client.get(reverse('events:detail', args=['public-event']))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Public Event')

    def test_event_list_search(self):
        resp = self.client.get(reverse('events:list') + '?q=public')
        self.assertContains(resp, 'Public Event')

    def test_event_list_filter_category(self):
        resp = self.client.get(reverse('events:list') + '?category=concert2')
        self.assertContains(resp, 'Public Event')

    def test_draft_event_not_visible(self):
        self.event.status = 'draft'
        self.event.save()
        resp = self.client.get(reverse('events:list'))
        self.assertNotContains(resp, 'Public Event')
