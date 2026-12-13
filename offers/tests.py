from decimal import Decimal
from django.test import TestCase
from django.urls import reverse
from accounts.models import User
from materials.models import Category, Material
from offers.models import Offer


class OfferNegotiationTests(TestCase):
    def setUp(self):
        self.seller = User.objects.create_user(
            username='offer_seller', password='password123', role=User.SELLER
        )
        self.customer = User.objects.create_user(
            username='offer_buyer', password='password123', role=User.CUSTOMER
        )
        self.category = Category.objects.create(name='Tiles', slug='tiles')
        self.material = Material.objects.create(
            seller=self.seller,
            category=self.category,
            name='Vitrified Tiles',
            condition=Material.NEW,
            quantity=200,
            unit=Material.SQ_FT,
            price_per_unit=Decimal('40.00'),
            location='Sector 5',
            status=Material.ACTIVE
        )

    def test_submit_offer_creates_pending_offer(self):
        """Customer submits offer which starts with PENDING status."""
        self.client.force_login(self.customer)
        response = self.client.post(reverse('offers:submit', kwargs={'material_pk': self.material.pk}), {
            'offered_price': '35.00',
            'quantity': 50,
            'message': 'Can I get 50 sq ft at 35?'
        })
        self.assertEqual(response.status_code, 302)
        offer = Offer.objects.get(material=self.material, buyer=self.customer)
        self.assertEqual(offer.status, Offer.PENDING)
        self.assertEqual(offer.offered_price, Decimal('35.00'))
        self.assertEqual(offer.quantity, 50)

    def test_seller_can_accept_offer(self):
        """Seller accepts pending offer; status transitions to ACCEPTED."""
        offer = Offer.objects.create(
            material=self.material,
            buyer=self.customer,
            seller=self.seller,
            offered_price=Decimal('35.00'),
            quantity=50,
            status=Offer.PENDING
        )
        self.client.force_login(self.seller)
        response = self.client.post(reverse('offers:respond', kwargs={'pk': offer.pk}), {
            'action': 'accept'
        })
        self.assertEqual(response.status_code, 302)
        offer.refresh_from_db()
        self.assertEqual(offer.status, Offer.ACCEPTED)

    def test_seller_can_reject_offer(self):
        """Seller rejects pending offer; status transitions to REJECTED."""
        offer = Offer.objects.create(
            material=self.material,
            buyer=self.customer,
            seller=self.seller,
            offered_price=Decimal('20.00'),
            quantity=50,
            status=Offer.PENDING
        )
        self.client.force_login(self.seller)
        response = self.client.post(reverse('offers:respond', kwargs={'pk': offer.pk}), {
            'action': 'reject'
        })
        self.assertEqual(response.status_code, 302)
        offer.refresh_from_db()
        self.assertEqual(offer.status, Offer.REJECTED)

    def test_counter_offer_flow(self):
        """Seller counters price, then customer accepts counter-offer."""
        offer = Offer.objects.create(
            material=self.material,
            buyer=self.customer,
            seller=self.seller,
            offered_price=Decimal('30.00'),
            quantity=50,
            status=Offer.PENDING
        )
        # 1. Seller counters
        self.client.force_login(self.seller)
        self.client.post(reverse('offers:respond', kwargs={'pk': offer.pk}), {
            'action': 'counter',
            'counter_price': '37.50',
            'seller_message': 'Best price is 37.50'
        })
        offer.refresh_from_db()
        self.assertEqual(offer.status, Offer.COUNTERED)
        self.assertEqual(offer.counter_price, Decimal('37.50'))

        # 2. Customer accepts counter
        self.client.force_login(self.customer)
        response = self.client.post(reverse('offers:customer_respond', kwargs={'pk': offer.pk}), {
            'action': 'accept_counter'
        })
        self.assertEqual(response.status_code, 302)
        offer.refresh_from_db()
        self.assertEqual(offer.status, Offer.ACCEPTED)
        self.assertEqual(offer.final_price, Decimal('37.50'))
