from django.test import TestCase
from django.urls import reverse
from accounts.models import User


class RolePermissionTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username='test_admin', password='password123', role=User.ADMIN, is_staff=True
        )
        self.seller = User.objects.create_user(
            username='test_seller', password='password123', role=User.SELLER
        )
        self.customer = User.objects.create_user(
            username='test_customer', password='password123', role=User.CUSTOMER
        )

    def test_unauthenticated_user_redirected_to_login(self):
        """Unauthenticated user trying to access protected views is redirected to login."""
        response = self.client.get(reverse('materials:seller_add_listing'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/accounts/login/', response.url)

    def test_customer_cannot_access_seller_add_listing(self):
        """A Customer cannot access Seller listing creation."""
        self.client.force_login(self.customer)
        response = self.client.get(reverse('materials:seller_add_listing'))
        self.assertEqual(response.status_code, 403)

    def test_seller_cannot_access_customer_reservations(self):
        """A Seller cannot access Customer my-reservations."""
        self.client.force_login(self.seller)
        response = self.client.get(reverse('reservations:list_customer'))
        self.assertEqual(response.status_code, 403)

    def test_admin_can_access_admin_users(self):
        """Admin can access the user management panel."""
        self.client.force_login(self.admin)
        response = self.client.get(reverse('accounts:admin_users'))
        self.assertEqual(response.status_code, 200)

    def test_customer_cannot_access_admin_users(self):
        """Customer is blocked from accessing admin user management."""
        self.client.force_login(self.customer)
        response = self.client.get(reverse('accounts:admin_users'))
        self.assertEqual(response.status_code, 403)

    def test_admin_can_access_executive_dashboard(self):
        """Admin can access the executive reports dashboard."""
        self.client.force_login(self.admin)
        response = self.client.get(reverse('reports:admin_dashboard'))
        self.assertEqual(response.status_code, 200)


    def test_logout_requires_post(self):
        self.client.force_login(self.customer)
        url = reverse('accounts:logout')
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertEqual(self.client.get(reverse('accounts:profile')).status_code, 200)
        self.assertRedirects(self.client.post(url), reverse('accounts:login'))
