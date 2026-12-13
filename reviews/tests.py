from decimal import Decimal
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from materials.models import Category, Material
from offers.models import Offer
from reservations.models import Reservation
from payments.models import Payment, Transaction
from reviews.models import Review


class ReviewFlowTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username='rev_admin', password='password123', role=User.ADMIN, is_staff=True
        )
        self.seller = User.objects.create_user(
            username='rev_seller', password='password123', role=User.SELLER
        )
        self.customer = User.objects.create_user(
            username='rev_customer', password='password123', role=User.CUSTOMER
        )
        self.other_customer = User.objects.create_user(
            username='rev_other', password='password123', role=User.CUSTOMER
        )
        self.category = Category.objects.create(name='Bricks', slug='bricks')
        self.material = Material.objects.create(
            seller=self.seller,
            category=self.category,
            name='Red Clay Bricks',
            description='Kiln fired bricks',
            condition=Material.NEW,
            quantity=500,
            reserved_qty=0,
            sold_qty=100,
            unit=Material.PCS,
            price_per_unit=Decimal('8.00'),
            location='Mumbai',
            status=Material.ACTIVE,
        )
        self.offer = Offer.objects.create(
            material=self.material,
            buyer=self.customer,
            seller=self.seller,
            offered_price=Decimal('7.50'),
            quantity=100,
            status=Offer.ACCEPTED,
        )
        self.reservation = Reservation.objects.create(
            customer=self.customer,
            material=self.material,
            offer=self.offer,
            quantity=100,
            agreed_price=Decimal('7.50'),
            status=Reservation.COMPLETED,
        )
        self.payment = Payment.objects.create(
            reservation=self.reservation,
            customer=self.customer,
            amount=Decimal('750.00'),
            method=Payment.UPI,
            status=Payment.SUCCESS,
        )
        self.txn = Transaction.objects.create(
            payment=self.payment,
            reservation=self.reservation,
            amount=Decimal('750.00'),
            status=Transaction.COMPLETED,
        )

    def test_submit_review_and_prevent_duplicate(self):
        self.client.force_login(self.customer)
        url = reverse('reviews:submit', kwargs={'transaction_pk': self.txn.pk})

        response = self.client.post(url, {'rating': '5', 'comment': 'Great bricks and fast pickup!'})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Review.objects.filter(transaction=self.txn).count(), 1)

        response2 = self.client.post(url, {'rating': '1', 'comment': 'Duplicate'})
        self.assertEqual(response2.status_code, 302)
        self.assertEqual(Review.objects.filter(transaction=self.txn).count(), 1)

    def test_seller_and_admin_review_views_and_moderation(self):
        review = Review.objects.create(
            reviewer=self.customer,
            seller=self.seller,
            transaction=self.txn,
            rating=4,
            comment='Solid quality material.',
        )

        self.client.force_login(self.seller)
        res_seller = self.client.get(reverse('reviews:seller_list'))
        self.assertEqual(res_seller.status_code, 200)
        self.assertContains(res_seller, 'Solid quality material.')

        self.client.force_login(self.admin)
        self.client.post(reverse('reviews:toggle_visibility', kwargs={'pk': review.pk}))
        review.refresh_from_db()
        self.assertTrue(review.is_hidden)

        self.client.force_login(self.seller)
        res_seller_after = self.client.get(reverse('reviews:seller_list'))
        self.assertNotContains(res_seller_after, 'Solid quality material.')

    def test_unrelated_customer_cannot_review_others_transaction(self):
        self.client.force_login(self.other_customer)
        response = self.client.post(
            reverse('reviews:submit', kwargs={'transaction_pk': self.txn.pk}),
            {'rating': '5', 'comment': 'Fake review'},
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(Review.objects.count(), 0)
