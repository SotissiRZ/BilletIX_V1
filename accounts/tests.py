from django.test import TestCase, Client
from django.urls import reverse
from accounts.models import User


class UserModelTest(TestCase):
    def test_create_buyer(self):
        u = User.objects.create_user('buyer_test', 'b@test.ma', 'pass', role='buyer')
        self.assertEqual(u.role, 'buyer')
        self.assertFalse(u.is_organizer)

    def test_create_organizer(self):
        u = User.objects.create_user('org_test', 'o@test.ma', 'pass', role='organizer')
        self.assertTrue(u.is_organizer)

    def test_user_str(self):
        u = User.objects.create_user('testuser', 't@test.ma', 'pass', first_name='Jean', last_name='Dupont')
        self.assertIn('Jean', str(u))


class AuthViewTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            'testlogin', 'tl@test.ma', 'testpass123',
            first_name='Test', last_name='User', role='buyer'
        )

    def test_login_page_ok(self):
        resp = self.client.get(reverse('accounts:login'))
        self.assertEqual(resp.status_code, 200)

    def test_register_page_ok(self):
        resp = self.client.get(reverse('accounts:register'))
        self.assertEqual(resp.status_code, 200)

    def test_login_valid(self):
        resp = self.client.post(reverse('accounts:login'), {
            'username': 'testlogin', 'password': 'testpass123'
        }, follow=True)
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context['user'].is_authenticated)

    def test_login_invalid(self):
        resp = self.client.post(reverse('accounts:login'), {
            'username': 'testlogin', 'password': 'wrongpassword'
        })
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(resp.context['user'].is_authenticated)

    def test_profile_requires_login(self):
        resp = self.client.get(reverse('accounts:profile'))
        self.assertEqual(resp.status_code, 302)
        self.assertIn('/accounts/login/', resp['Location'])

    def test_logout(self):
        self.client.login(username='testlogin', password='testpass123')
        resp = self.client.get(reverse('accounts:logout'), follow=True)
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(resp.context['user'].is_authenticated)
