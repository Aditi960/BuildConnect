import hashlib
import hmac
import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from datetime import timedelta
from decimal import Decimal
from unittest.mock import MagicMock, patch

from django.db import connections
from django.test import Client, TestCase, TransactionTestCase, override_settings, skipUnlessDBFeature
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from materials.models import Category, Material
from offers.models import Offer
from payments.models import Payment, RefundReview, Transaction
from reservations.models import Reservation


class PaymentFixture:
    def setUp(self):
        self.admin = User.objects.create_user(
            username='pay_admin', password='password123', role=User.ADMIN, is_staff=True
        )
        self.seller = User.objects.create_user(
            username='pay_seller', password='password123', role=User.SELLER
        )
        self.customer = User.objects.create_user(
            username='pay_customer', password='password123', role=User.CUSTOMER
        )
        self.other_customer = User.objects.create_user(
            username='other_customer', password='password123', role=User.CUSTOMER
        )
        self.category = Category.objects.create(name='Steel', slug='steel')
        self.material = Material.objects.create(
            seller=self.seller,
            category=self.category,
            name='TMT Bars 12mm',
            description='High strength steel bars',
            condition=Material.NEW,
            quantity=100,
            reserved_qty=20,
            sold_qty=0,
            unit=Material.KG,
            price_per_unit=Decimal('60.00'),
            location='Pune',
            status=Material.ACTIVE,
        )
        self.offer = Offer.objects.create(
            material=self.material,
            buyer=self.customer,
            seller=self.seller,
            offered_price=Decimal('55.00'),
            quantity=20,
            status=Offer.ACCEPTED,
        )
        self.reservation = Reservation.objects.create(
            customer=self.customer,
            material=self.material,
            offer=self.offer,
            quantity=20,
            agreed_price=Decimal('55.00'),
            status=Reservation.ACTIVE,
        )

class PaymentFlowTests(PaymentFixture, TestCase):
    def _request_cash(self):
        self.client.force_login(self.customer)
        return self.client.post(
            reverse('payments:pay', kwargs={'reservation_pk': self.reservation.pk}),
            {'method': Payment.CASH},
        )

    def _confirm_cash(self):
        self.client.force_login(self.seller)
        return self.client.post(reverse('payments:confirm_cash', args=[self.reservation.pk]))

    def test_cash_payment_completes_reservation_and_updates_stock(self):
        self.assertEqual(self._request_cash().status_code, 302)
        payment = Payment.objects.get(reservation=self.reservation)
        self.assertEqual(payment.status, Payment.PENDING)
        self.assertEqual(self.client.get(reverse('payments:confirmation', args=[payment.pk])).status_code, 302)
        self.assertEqual(self.client.post(reverse('payments:confirm_cash', args=[self.reservation.pk])).status_code, 403)
        self.assertFalse(Transaction.objects.filter(payment=payment).exists())
        self.assertEqual(self._confirm_cash().status_code, 302)

        self.reservation.refresh_from_db()
        self.material.refresh_from_db()
        self.assertEqual(self.reservation.status, Reservation.COMPLETED)
        self.assertEqual(self.material.reserved_qty, 0)
        self.assertEqual(self.material.sold_qty, 20)
        self.assertEqual(self.material.available_qty, 80)

        payment = Payment.objects.get(reservation=self.reservation)
        self.assertEqual(payment.status, Payment.SUCCESS)
        self.assertIsNotNone(payment.paid_at)
        self.assertEqual(payment.amount, Decimal('1100.00'))
        self.assertTrue(Transaction.objects.filter(payment=payment).exists())

    def test_duplicate_payment_does_not_double_sell_stock(self):
        self.client.force_login(self.customer)
        url = reverse('payments:pay', kwargs={'reservation_pk': self.reservation.pk})
        self.client.post(url, {'method': Payment.CASH})
        response = self.client.post(url, {'method': Payment.CASH})
        self.assertEqual(response.status_code, 302)

        self._confirm_cash()
        self._confirm_cash()
        self.material.refresh_from_db()
        self.assertEqual(self.material.sold_qty, 20)
        self.assertEqual(Payment.objects.filter(reservation=self.reservation).count(), 1)

    def test_expired_reservation_cannot_be_paid_and_releases_stock(self):
        self.reservation.expires_at = timezone.now() - timedelta(hours=1)
        self.reservation.save()

        self.client.force_login(self.customer)
        response = self.client.post(
            reverse('payments:pay', kwargs={'reservation_pk': self.reservation.pk}),
            {'method': Payment.CASH},
        )
        self.assertEqual(response.status_code, 302)

        self.reservation.refresh_from_db()
        self.material.refresh_from_db()
        self.assertEqual(self.reservation.status, Reservation.EXPIRED)
        self.assertEqual(self.material.reserved_qty, 0)
        self.assertEqual(self.material.sold_qty, 0)
        self.assertFalse(Payment.objects.filter(reservation=self.reservation).exists())

    def test_payment_confirmation_authorization(self):
        self._request_cash()
        self._confirm_cash()
        self.client.force_login(self.customer)
        payment = Payment.objects.get(reservation=self.reservation)
        conf_url = reverse('payments:confirmation', kwargs={'pk': payment.pk})

        self.assertEqual(self.client.get(conf_url).status_code, 200)

        self.client.force_login(self.seller)
        self.assertEqual(self.client.get(conf_url).status_code, 200)

        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(conf_url).status_code, 200)

        self.client.force_login(self.other_customer)
        self.assertEqual(self.client.get(conf_url).status_code, 403)

    @override_settings(RAZORPAY_KEY_ID='', RAZORPAY_KEY_SECRET='')
    def test_razorpay_create_order_requires_keys(self):
        self.client.force_login(self.customer)
        resp = self.client.post(
            reverse('payments:razorpay_create_order', kwargs={'reservation_pk': self.reservation.pk}),
            content_type='application/json',
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn('not configured', resp.json()['error'])

    @override_settings(RAZORPAY_KEY_ID='rzp_test_demo123', RAZORPAY_KEY_SECRET='demo_secret_xyz', RAZORPAY_CURRENCY='INR')
    @patch('payments.razorpay_client.razorpay.Client')
    def test_razorpay_order_and_real_hmac_signature_verification(self, mock_client_cls):
        # Mock only the outbound order.create HTTP call; keep real HMAC verification via razorpay.Utility
        import razorpay as real_razorpay
        mock_instance = MagicMock()
        mock_instance.auth = ('rzp_test_demo123', 'demo_secret_xyz')
        mock_instance.order.create.return_value = {
            'id': 'order_RzpTest001',
            'amount': 110000,
            'currency': 'INR',
        }
        mock_instance.payment.fetch.return_value = {
            'id': 'pay_RzpTest999',
            'order_id': 'order_RzpTest001',
            'amount': 110000,
            'currency': 'INR',
            'status': 'captured',
        }
        mock_instance.utility = real_razorpay.Utility(mock_instance)
        mock_client_cls.return_value = mock_instance

        self.client.force_login(self.customer)

        # 1. Create order
        create_resp = self.client.post(
            reverse('payments:razorpay_create_order', kwargs={'reservation_pk': self.reservation.pk}),
            content_type='application/json',
        )
        self.assertEqual(create_resp.status_code, 200)
        order_data = create_resp.json()
        self.assertEqual(order_data['order_id'], 'order_RzpTest001')
        self.assertEqual(order_data['amount'], 110000)
        retry = self.client.post(reverse('payments:razorpay_create_order', args=[self.reservation.pk]))
        self.assertEqual(retry.json()['order_id'], order_data['order_id'])
        mock_instance.order.create.assert_called_once()


        # Verify paise passed to Razorpay order API
        create_call_data = mock_instance.order.create.call_args.kwargs['data']
        self.assertEqual(create_call_data['amount'], 110000)
        self.assertEqual(create_call_data['currency'], 'INR')

        # 2. Tampered signature must be rejected and leave reservation ACTIVE
        bad_verify = self.client.post(
            reverse('payments:razorpay_verify'),
            data=json.dumps({
                'razorpay_order_id': 'order_RzpTest001',
                'razorpay_payment_id': 'pay_RzpTest999',
                'razorpay_signature': 'invalid_signature',
            }),
            content_type='application/json',
        )
        self.assertEqual(bad_verify.status_code, 400)
        self.reservation.refresh_from_db()
        self.assertEqual(self.reservation.status, Reservation.ACTIVE)

        # 3. Valid HMAC-SHA256 signature must complete payment & transfer stock
        msg = 'order_RzpTest001|pay_RzpTest999'.encode('utf-8')
        valid_sig = hmac.new(b'demo_secret_xyz', msg, hashlib.sha256).hexdigest()

        ok_verify = self.client.post(
            reverse('payments:razorpay_verify'),
            data=json.dumps({
                'razorpay_order_id': 'order_RzpTest001',
                'razorpay_payment_id': 'pay_RzpTest999',
                'razorpay_signature': valid_sig,
            }),
            content_type='application/json',
        )
        self.assertEqual(ok_verify.status_code, 200)
        self.assertEqual(ok_verify.json()['status'], 'success')

        self.reservation.refresh_from_db()
        self.material.refresh_from_db()
        payment = Payment.objects.get(reservation=self.reservation)
        self.assertEqual(payment.method, Payment.RAZORPAY)
        self.assertEqual(payment.status, Payment.SUCCESS)
        self.assertEqual(payment.razorpay_order_id, 'order_RzpTest001')
        self.assertEqual(payment.razorpay_payment_id, 'pay_RzpTest999')
        self.assertIsNotNone(payment.paid_at)
        self.assertEqual(self.reservation.status, Reservation.COMPLETED)
        self.assertEqual(self.material.reserved_qty, 0)
        self.assertEqual(self.material.sold_qty, 20)
        self.assertTrue(Transaction.objects.filter(payment=payment).exists())


    @override_settings(RAZORPAY_KEY_ID='rzp_test_demo', RAZORPAY_KEY_SECRET='test-key')
    @patch('payments.razorpay_client.razorpay.Client')
    def test_retry_recovers_gateway_order_after_ambiguous_failure(self, client_cls):
        order_api = client_cls.return_value.order
        order_api.create.side_effect = TimeoutError('response lost')
        self.client.force_login(self.customer)
        url = reverse('payments:razorpay_create_order', args=[self.reservation.pk])
        with self.assertLogs('payments.views', level='ERROR'):
            self.assertEqual(self.client.post(url).status_code, 500)

        payment = Payment.objects.get(reservation=self.reservation)
        receipt = order_api.create.call_args.kwargs['data']['receipt']
        order_api.all.return_value = {'items': [{
            'id': 'order_recovered', 'receipt': receipt, 'amount': 110000, 'currency': 'INR',
        }]}
        self.assertIsNone(payment.razorpay_order_id)
        self.assertEqual(self.client.post(url).json()['order_id'], 'order_recovered')
        order_api.all.assert_called_once_with({'receipt': receipt}, timeout=(3, 5))
        order_api.create.assert_called_once()

    def _create_online_payment(self):
        return Payment.objects.create(
            reservation=self.reservation, customer=self.customer, method=Payment.RAZORPAY,
            amount=self.reservation.total_amount, razorpay_order_id='order_test',
        )

    def _send_capture(self, signature=None, payment_id='pay_test', amount=110000):
        payload = json.dumps({
            'event': 'payment.captured',
            'payload': {'payment': {'entity': {
                'id': payment_id, 'order_id': 'order_test', 'amount': amount,
                'currency': 'INR', 'status': 'captured',
            }}},
        })
        return self.client.post(
            reverse('payments:razorpay_webhook'), payload, content_type='application/json',
            headers={'X-Razorpay-Signature': signature or hmac.new(
                b'webhook-test', payload.encode(), hashlib.sha256,
            ).hexdigest()},
        )

    @override_settings(RAZORPAY_WEBHOOK_SECRET='webhook-test')
    def test_webhook_fulfils_without_browser_and_is_idempotent(self):
        payment = self._create_online_payment()
        self.assertEqual(self._send_capture(signature='invalid').status_code, 400)
        self.assertEqual(self._send_capture().json()['status'], 'success')
        self.assertEqual(self._send_capture().json()['status'], 'success')
        payment.refresh_from_db()
        self.material.refresh_from_db()
        self.assertEqual(payment.status, Payment.SUCCESS)
        self.assertEqual(self.material.sold_qty, 20)
        self.assertEqual(Transaction.objects.filter(payment=payment).count(), 1)

    @override_settings(RAZORPAY_WEBHOOK_SECRET='webhook-test')
    def test_capture_after_expiry_releases_stock_and_queues_one_refund(self):
        payment = self._create_online_payment()
        self.reservation.expires_at = timezone.now() - timedelta(minutes=1)
        self.reservation.save(update_fields=['expires_at'])
        self.assertEqual(self._send_capture().json()['status'], 'refund_review')
        self.assertEqual(self._send_capture().json()['status'], 'refund_review')
        payment.refresh_from_db()
        self.material.refresh_from_db()
        self.reservation.refresh_from_db()
        self.assertEqual(payment.status, Payment.REFUND_REVIEW)
        self.assertEqual(self.reservation.status, Reservation.EXPIRED)
        self.assertEqual(self.material.reserved_qty, 0)
        self.assertEqual(self.material.sold_qty, 0)
        self.assertEqual(RefundReview.objects.filter(payment=payment).count(), 1)
        self.assertFalse(Transaction.objects.filter(payment=payment).exists())

    @override_settings(RAZORPAY_WEBHOOK_SECRET='webhook-test')
    def test_capture_after_cancellation_preserves_stock(self):
        payment = self._create_online_payment()
        self.client.force_login(self.customer)
        self.client.post(reverse('reservations:cancel', args=[self.reservation.pk]))
        self.client.logout()
        self.assertEqual(self._send_capture().json()['status'], 'refund_review')
        self.reservation.refresh_from_db()
        self.material.refresh_from_db()
        self.assertEqual(self.reservation.status, Reservation.CANCELLED)
        self.assertEqual(self.material.reserved_qty, 0)
        self.assertEqual(self.material.sold_qty, 0)
        self.assertTrue(RefundReview.objects.filter(payment=payment).exists())

    @override_settings(RAZORPAY_WEBHOOK_SECRET='webhook-test')
    def test_wrong_amount_and_duplicate_capture_go_to_refund_review(self):
        payment = self._create_online_payment()
        self.assertEqual(self._send_capture(payment_id='pay_wrong', amount=120000).json()['status'], 'refund_review')
        self.assertEqual(self._send_capture().json()['status'], 'success')
        self.assertEqual(self._send_capture(payment_id='pay_duplicate').json()['status'], 'refund_review')
        self.material.refresh_from_db()
        self.assertEqual(self.material.sold_qty, 20)
        self.assertEqual(RefundReview.objects.filter(payment=payment).count(), 2)


class StockConcurrencyTests(PaymentFixture, TransactionTestCase):
    @skipUnlessDBFeature('has_select_for_update')
    def test_cash_confirmation_racing_cancellation_only_releases_stock_once(self):
        # A separate reservation's stock must survive either outcome of the race.
        self.material.reserved_qty = 25
        self.material.save(update_fields=['reserved_qty'])
        payment = Payment.objects.create(
            reservation=self.reservation, customer=self.customer,
            method=Payment.CASH, amount=self.reservation.total_amount,
        )
        start = Barrier(2)

        def submit(user_id, route):
            try:
                client = Client()
                client.force_login(User.objects.get(pk=user_id))
                start.wait(timeout=10)
                return client.post(reverse(route, args=[self.reservation.pk])).status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            cancel = pool.submit(submit, self.customer.pk, 'reservations:cancel')
            confirm = pool.submit(submit, self.seller.pk, 'payments:confirm_cash')
            self.assertEqual(cancel.result(timeout=15), 302)
            self.assertEqual(confirm.result(timeout=15), 302)
        self.reservation.refresh_from_db()
        self.material.refresh_from_db()
        payment.refresh_from_db()
        self.assertEqual(self.material.reserved_qty, 5)
        if self.reservation.status == Reservation.COMPLETED:
            self.assertEqual(payment.status, Payment.SUCCESS)
            self.assertEqual(self.material.sold_qty, 20)
        else:
            self.assertEqual(self.reservation.status, Reservation.CANCELLED)
            self.assertEqual(payment.status, Payment.VOID)
            self.assertEqual(self.material.sold_qty, 0)
            self.assertFalse(Transaction.objects.filter(payment=payment).exists())
