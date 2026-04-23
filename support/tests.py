from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone
from datetime import timedelta
from accounts.models import User
from events.models import Category, Event, TicketType, OrganizerProfile
from tickets.models import Order, Ticket
from affiliates.models import AffiliateLink, AffiliateConversion
from support.models import SupportTicket, FAQ


def make_full_setup():
    cat = Category.objects.create(name='AdvTest', slug='adv-test-cat', icon='🔌')
    org_user = User.objects.create_user('adv_org', 'o@adv.ma', 'pass', role='organizer')
    org = OrganizerProfile.objects.create(user=org_user, company_name='AdvOrg', status='approved')
    event = Event.objects.create(
        organizer=org, category=cat, title='Advanced Test Event', slug='advanced-test-event',
        description='Test', venue_name='V', venue_address='A', city='Casa',
        start_datetime=timezone.now() + timedelta(days=14),
        total_capacity=200, status='published',
    )
    tt = TicketType.objects.create(event=event, name='Standard', type='standard',
        price=300, quantity=200, is_active=True, position=1)
    buyer = User.objects.create_user('adv_buyer', 'b@adv.ma', 'pass', role='buyer')
    order = Order.objects.create(user=buyer, event=event, buyer_name='Test Buyer',
        buyer_email='b@adv.ma', subtotal=600, service_fees=18, total=618,
        status='confirmed', confirmed_at=timezone.now())
    ticket = Ticket.objects.create(order=order, ticket_type=tt, quantity=2,
        holder_name='Test Buyer', holder_email='b@adv.ma', status='valid')
    return org, event, tt, buyer, order, ticket, org_user


class AffiliateLinkTest(TestCase):
    def setUp(self):
        self.org, self.event, self.tt, self.buyer, self.order, self.ticket, self.org_user = make_full_setup()
        self.affiliate = User.objects.create_user('influencer', 'inf@test.ma', 'pass', role='buyer')
        self.link = AffiliateLink.objects.create(
            organizer=self.org, event=self.event, affiliate=self.affiliate,
            name='Instagram @influencer', commission_rate=8)

    def test_link_code_auto_generated(self):
        self.assertTrue(self.link.code.startswith('AFF'))

    def test_link_code_unique(self):
        link2 = AffiliateLink.objects.create(
            organizer=self.org, event=self.event, affiliate=self.affiliate,
            name='Link 2', commission_rate=5)
        self.assertNotEqual(self.link.code, link2.code)

    def test_conversion_rate_zero_clicks(self):
        self.assertEqual(self.link.conversion_rate, 0)

    def test_conversion_rate_calculation(self):
        self.link.clicks = 100; self.link.conversions = 15; self.link.save()
        self.assertEqual(self.link.conversion_rate, 15.0)

    def test_track_click_view(self):
        client = Client()
        resp = client.get(reverse('affiliates:track', args=[self.link.code]))
        self.assertIn(resp.status_code, [301, 302])
        self.link.refresh_from_db()
        self.assertEqual(self.link.clicks, 1)

    def test_track_click_invalid_code(self):
        resp = Client().get(reverse('affiliates:track', args=['INVALID00']))
        self.assertEqual(resp.status_code, 404)

    def test_track_stores_session(self):
        client = Client()
        client.get(reverse('affiliates:track', args=[self.link.code]))
        self.assertEqual(client.session.get('aff_code'), self.link.code)

    def test_affiliate_dashboard_requires_auth(self):
        resp = Client().get(reverse('affiliates:dashboard'))
        self.assertEqual(resp.status_code, 302)

    def test_affiliate_dashboard_authenticated(self):
        client = Client(); client.login(username='influencer', password='pass')
        resp = client.get(reverse('affiliates:dashboard'))
        self.assertEqual(resp.status_code, 200)

    def test_str(self):
        self.assertIn(self.link.code, str(self.link))


class SupportTicketTest(TestCase):
    def setUp(self):
        self.client = Client()

    def test_reference_auto_generated(self):
        t = SupportTicket.objects.create(name='T', email='t@t.ma',
            subject='S', category='ticket', message='M')
        self.assertTrue(t.reference.startswith('SUP-'))

    def test_create_ticket_view(self):
        resp = self.client.post(reverse('support:create_ticket'), {
            'name': 'Jean Dupont', 'email': 'jean@test.ma',
            'subject': 'Billet non reçu', 'category': 'ticket',
            'message': 'Je n\'ai pas reçu mon billet.'}, follow=True)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(SupportTicket.objects.count(), 1)

    def test_help_center_loads(self):
        resp = self.client.get(reverse('support:help_center'))
        self.assertEqual(resp.status_code, 200)

    def test_ticket_detail_loads(self):
        t = SupportTicket.objects.create(name='T', email='t@t.ma',
            subject='S', category='other', message='M')
        resp = self.client.get(reverse('support:ticket_detail', args=[t.pk]))
        self.assertEqual(resp.status_code, 200)

    def test_payment_category_sets_high_priority(self):
        self.client.post(reverse('support:create_ticket'), {
            'name': 'Test', 'email': 't@t.ma', 'subject': 'Charged twice',
            'category': 'payment', 'message': 'I was charged twice.'})
        t = SupportTicket.objects.first()
        self.assertEqual(t.priority, 'high')

    def test_faq_visible(self):
        FAQ.objects.create(question='Comment télécharger mon billet ?',
            answer='Dans Mes billets.', category='achat', is_published=True)
        resp = self.client.get(reverse('support:help_center'))
        self.assertContains(resp, 'Comment télécharger mon billet ?')

    def test_faq_unpublished_hidden(self):
        FAQ.objects.create(question='Question cachée', answer='R.',
            category='achat', is_published=False)
        resp = self.client.get(reverse('support:help_center'))
        self.assertNotContains(resp, 'Question cachée')


from django.test import override_settings

@override_settings(MIDDLEWARE=[m for m in [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
] if True])
class ExportTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.org, self.event, self.tt, self.buyer, self.order, self.ticket, self.org_user = make_full_setup()
        self.client.login(username='adv_org', password='pass')

    def test_export_participants_csv(self):
        resp = self.client.get(
            reverse('organizer:export_participants', args=[self.event.pk]) + '?format=csv')
        self.assertEqual(resp.status_code, 200)
        self.assertIn('text/csv', resp['Content-Type'])
        self.assertIn('b@adv.ma', resp.content.decode('utf-8-sig'))

    def test_export_orders_csv(self):
        resp = self.client.get(
            reverse('organizer:export_orders', args=[self.event.pk]) + '?format=csv')
        self.assertEqual(resp.status_code, 200)
        self.assertIn(self.order.reference, resp.content.decode('utf-8-sig'))

    def test_export_scan_logs_csv(self):
        from scanner.models import ScanLog
        ScanLog.objects.create(ticket_id=str(self.ticket.id), event=self.event,
            scanned_by=self.org_user, result='valid', gate='A')
        resp = self.client.get(reverse('organizer:export_scans', args=[self.event.pk]))
        self.assertEqual(resp.status_code, 200)
        self.assertIn('valid', resp.content.decode('utf-8-sig').lower())

    def test_export_requires_organizer(self):
        c = Client(); c.login(username='adv_buyer', password='pass')
        resp = c.get(reverse('organizer:export_participants', args=[self.event.pk]))
        self.assertEqual(resp.status_code, 403)

    def test_admin_export_orders(self):
        User.objects.create_superuser('adv_admin', 'a@adv.ma', 'pass', role='admin')
        c = Client(); c.login(username='adv_admin', password='pass')
        resp = c.get(reverse('dashboard_admin:export_orders'))
        self.assertEqual(resp.status_code, 200)
        self.assertIn('text/csv', resp['Content-Type'])

    def test_admin_export_users(self):
        User.objects.create_superuser('adv_admin2', 'a2@adv.ma', 'pass', role='admin')
        c = Client(); c.login(username='adv_admin2', password='pass')
        resp = c.get(reverse('dashboard_admin:export_users'))
        self.assertEqual(resp.status_code, 200)
        self.assertIn('text/csv', resp['Content-Type'])


class CMIGatewayTest(TestCase):
    def _make_order(self):
        cat = Category.objects.create(name='CMI', slug='cmi-t', icon='💳')
        org_user = User.objects.create_user('cmi_org', 'cmi@t.ma', 'pass', role='organizer')
        org = OrganizerProfile.objects.create(user=org_user, company_name='CMI', status='approved')
        event = Event.objects.create(organizer=org, category=cat, title='CMI', slug='cmi-ev',
            description='T', venue_name='V', venue_address='A', city='C',
            start_datetime=timezone.now()+timedelta(days=5), total_capacity=100, status='published')
        buyer = User.objects.create_user('cmi_b', 'cb@t.ma', 'pass')
        return Order.objects.create(user=buyer, event=event, buyer_name='CMI Buyer',
            buyer_email='cb@t.ma', subtotal=500, service_fees=15, total=515, status='pending')

    def test_build_payment_form(self):
        from payments.gateways import CMIGateway
        order = self._make_order()
        result = CMIGateway().initiate(order)
        form = result['form_fields']
        self.assertIn('hash', form)
        self.assertIn('clientid', form)
        self.assertEqual(form['currency'], '504')
        self.assertEqual(form['oid'], str(order.reference))

    def test_mobile_money(self):
        from payments.gateways import OrangeMoneyGateway
        order = self._make_order()
        r = OrangeMoneyGateway().initiate(order)
        self.assertEqual(r['status'], 'pending')
        self.assertIn('transaction_id', r)
