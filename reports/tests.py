import csv
import re
from datetime import timedelta
from django.utils import timezone
from decimal import Decimal
from io import StringIO
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from materials.models import Category, Material
from offers.models import Offer
from reservations.models import Reservation
from payments.models import Payment, Transaction
from reports.utils import export_csv


class ReportsAccuracyTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username='rep_admin', password='password123', role=User.ADMIN, is_staff=True
        )
        self.seller = User.objects.create_user(
            username='rep_seller', password='password123', role=User.SELLER
        )
        self.customer = User.objects.create_user(
            username='rep_customer', password='password123', role=User.CUSTOMER
        )
        self.category = Category.objects.create(name='Cement', slug='cement')
        self.material = Material.objects.create(
            seller=self.seller,
            category=self.category,
            name='OPC 53 Cement',
            description='Fresh cement bags',
            condition=Material.NEW,
            quantity=50,
            reserved_qty=0,
            sold_qty=10,
            unit=Material.BAG,
            price_per_unit=Decimal('380.00'),
            location='Delhi',
            status=Material.ACTIVE,
        )
        self.offer = Offer.objects.create(
            material=self.material,
            buyer=self.customer,
            seller=self.seller,
            offered_price=Decimal('360.00'),
            quantity=10,
            status=Offer.ACCEPTED,
        )
        self.reservation = Reservation.objects.create(
            customer=self.customer,
            material=self.material,
            offer=self.offer,
            quantity=10,
            agreed_price=Decimal('360.00'),
            status=Reservation.COMPLETED,
        )
        self.payment = Payment.objects.create(
            reservation=self.reservation,
            customer=self.customer,
            amount=Decimal('3600.00'),
            method=Payment.UPI,
            status=Payment.SUCCESS,
        )
        self.txn = Transaction.objects.create(
            payment=self.payment,
            reservation=self.reservation,
            amount=Decimal('3600.00'),
            status=Transaction.COMPLETED,
        )

    def test_admin_dashboard_and_csv_export(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse('reports:admin_dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['total_users'], 3)
        self.assertEqual(response.context['active_materials'], 1)
        self.assertEqual(response.context['total_revenue'], Decimal('3600.00'))

        csv_resp = self.client.get(reverse('reports:admin_sales') + '?export=csv')
        self.assertEqual(csv_resp.status_code, 200)
        self.assertEqual(csv_resp['Content-Type'], 'text/csv')
        self.assertIn('OPC 53 Cement', csv_resp.content.decode('utf-8'))

    def test_seller_and_customer_dashboard_totals(self):
        self.client.force_login(self.seller)
        s_resp = self.client.get(reverse('reports:seller_dashboard'))
        self.assertEqual(s_resp.status_code, 200)
        self.assertEqual(s_resp.context['total_revenue'], Decimal('3600.00'))

        self.client.force_login(self.customer)
        c_resp = self.client.get(reverse('reports:customer_dashboard'))
        self.assertEqual(c_resp.status_code, 200)
        self.assertEqual(c_resp.context['total_spent'], Decimal('3600.00'))


    def test_csv_exports_spreadsheet_input_as_text(self):
        response = export_csv('example', ['Name', 'Signed amount'], [['  =1+1', Decimal('-1.00')]])
        exported = list(csv.reader(StringIO(response.content.decode())))
        self.assertEqual(exported[1], ["'  =1+1", '-1.00'])


    def test_buyer_and_seller_dashboard_action_links(self):
        now = timezone.now()
        other_buyer = User.objects.create(username='second-buyer', role=User.CUSTOMER)
        other_seller = User.objects.create(username='second-seller', role=User.SELLER)
        other_material = Material.objects.get(pk=self.material.pk)
        other_material.pk = None
        other_material.seller = other_seller
        other_material.save()

        def offer(buyer, material, status):
            return Offer.objects.create(buyer=buyer, material=material, seller=material.seller,
                                        status=status, offered_price=100, quantity=1)

        def reservation(buyer, material, hours, cash=False):
            row = Reservation.objects.create(
                customer=buyer, material=material, offer=offer(buyer, material, Offer.ACCEPTED),
                quantity=1, agreed_price=100, expires_at=now + timedelta(hours=hours),
            )
            if cash:
                Payment.objects.create(customer=buyer, reservation=row, amount=100,
                                       method=Payment.CASH, status=Payment.PENDING)
            return row.pk

        counter = offer(self.customer, other_material, Offer.COUNTERED)
        pending = offer(other_buyer, self.material, Offer.PENDING)
        shared = reservation(self.customer, self.material, 2, cash=True)
        buyer_only = reservation(self.customer, other_material, 36, cash=True)
        seller_only = reservation(other_buyer, self.material, 6)
        reservation(self.customer, self.material, -1, cash=True)

        for user, role, expected in [
            (self.customer, 'customer', [{counter.pk}, {shared}, {shared, buyer_only}]),
            (self.seller, 'seller', [{pending.pk}, {shared, seller_only}, {shared}]),
            (other_seller, 'seller', [set(), set(), {buyer_only}]),
        ]:
            with self.subTest(user=user.username):
                self.client.force_login(user)
                page = self.client.get(reverse(f'reports:{role}_dashboard'))
                links = re.findall(r'class="dashboard-action" href="([^"]+)">\s*<strong>(\d+)</strong>',
                                   page.content.decode())
                self.assertEqual(len(links), 3)
                for (url, count), wanted in zip(links, expected):
                    self.assertEqual(int(count), len(wanted))
                    result = self.client.get(url)
                    self.assertEqual(result.status_code, 200)
                    self.assertEqual({row.pk for row in result.context['page_obj']}, wanted)
