from decimal import Decimal
from datetime import timedelta
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from accounts.models import User
from materials.models import Category, Material
from offers.models import Offer
from reservations.models import Reservation
from reservations.management.commands.expire_reservations import Command as ExpireCommand


class ReservationStockTests(TestCase):
    def setUp(self):
        self.seller = User.objects.create_user(
            username='res_seller', password='password123', role=User.SELLER
        )
        self.customer = User.objects.create_user(
            username='res_buyer', password='password123', role=User.CUSTOMER
        )
        self.category = Category.objects.create(name='Timber', slug='timber')
        self.material = Material.objects.create(
            seller=self.seller,
            category=self.category,
            name='Teak Planks',
            condition=Material.LIKE_NEW,
            quantity=100,
            reserved_qty=0,
            sold_qty=0,
            unit=Material.PCS,
            price_per_unit=Decimal('300.00'),
            location='Yard 2',
            status=Material.ACTIVE
        )
        self.accepted_offer = Offer.objects.create(
            material=self.material,
            buyer=self.customer,
            seller=self.seller,
            offered_price=Decimal('280.00'),
            quantity=30,
            status=Offer.ACCEPTED
        )

    def test_direct_purchase_for_both_pricing_modes(self):
        self.client.force_login(self.customer)
        url = reverse('reservations:buy_now', args=[self.material.pk])
        for pricing in ('fixed', 'negotiable'):
            self.material.pricing = pricing
            self.material.save(update_fields=['pricing'])
            if pricing == 'fixed':
                self.client.post(reverse('offers:submit', args=[self.material.pk]), {'quantity': 1, 'offered_price': 5})
                self.assertEqual(self.material.offers.count(), 1)
            review = self.client.get(url, {'quantity': 10})
            data = {'token': review.context['token'], 'price': 1}
            first = self.client.post(url, data)
            self.assertEqual(self.client.post(url, data).url, first.url)
        self.material.refresh_from_db()
        self.assertEqual(self.material.reserved_qty, 20)
        self.assertEqual(self.material.reservations.filter(offer=None, agreed_price=300).count(), 2)
        self.assertRedirects(self.client.get(url, {'quantity': 81}), reverse('materials:detail', args=[self.material.pk]), fetch_redirect_response=False)

    def test_create_reservation_locks_stock(self):
        """Confirming reservation increments reserved_qty and lowers available_qty."""
        self.client.force_login(self.customer)
        response = self.client.post(reverse('reservations:create', kwargs={'offer_pk': self.accepted_offer.pk}))
        self.assertEqual(response.status_code, 302)

        reservation = Reservation.objects.get(offer=self.accepted_offer)
        self.assertEqual(reservation.status, Reservation.ACTIVE)
        self.assertEqual(reservation.quantity, 30)
        self.assertEqual(reservation.agreed_price, Decimal('280.00'))

        self.material.refresh_from_db()
        self.assertEqual(self.material.reserved_qty, 30)
        self.assertEqual(self.material.available_qty, 70)

    def test_cannot_over_reserve_beyond_available_stock(self):
        """Attempting to reserve more than available stock is rejected."""
        # Material only has 100 units. Make an offer for 150 units.
        large_offer = Offer.objects.create(
            material=self.material,
            buyer=self.customer,
            seller=self.seller,
            offered_price=Decimal('280.00'),
            quantity=150,
            status=Offer.ACCEPTED
        )
        self.client.force_login(self.customer)
        response = self.client.post(reverse('reservations:create', kwargs={'offer_pk': large_offer.pk}))
        # Should redirect back to offer detail with error message
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Reservation.objects.filter(offer=large_offer).exists())

    def test_cancel_reservation_releases_stock(self):
        """Cancelling an active reservation returns stock to available pool."""
        reservation = Reservation.objects.create(
            customer=self.customer,
            material=self.material,
            offer=self.accepted_offer,
            quantity=30,
            agreed_price=Decimal('280.00'),
            status=Reservation.ACTIVE
        )
        self.material.reserved_qty = 30
        self.material.save()

        self.client.force_login(self.customer)
        response = self.client.post(reverse('reservations:cancel', kwargs={'pk': reservation.pk}))
        self.assertEqual(response.status_code, 302)

        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.CANCELLED)

        self.material.refresh_from_db()
        self.assertEqual(self.material.reserved_qty, 0)
        self.assertEqual(self.material.available_qty, 100)

    def test_expire_reservations_management_command(self):
        """Management command correctly expires reservations older than 48h and returns stock."""
        past_time = timezone.now() - timedelta(hours=50)
        reservation = Reservation.objects.create(
            customer=self.customer,
            material=self.material,
            offer=self.accepted_offer,
            quantity=25,
            agreed_price=Decimal('280.00'),
            status=Reservation.ACTIVE,
            expires_at=past_time
        )
        self.material.reserved_qty = 25
        self.material.save()

        # Run command
        cmd = ExpireCommand()
        cmd.handle()

        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.EXPIRED)

        self.material.refresh_from_db()
        self.assertEqual(self.material.reserved_qty, 0)
        self.assertEqual(self.material.available_qty, 100)
