from decimal import Decimal
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from accounts.models import User
from materials.models import Category, Material


class MaterialModelTests(TestCase):
    def setUp(self):
        self.seller = User.objects.create_user(
            username='mat_seller', password='password123', role=User.SELLER
        )
        self.category = Category.objects.create(name='Pipes', slug='pipes')

    def test_available_qty_calculation(self):
        """available_qty must accurately equal quantity - reserved_qty - sold_qty."""
        mat = Material.objects.create(
            seller=self.seller,
            category=self.category,
            name='PVC Pipe 1 inch',
            condition=Material.NEW,
            quantity=100,
            reserved_qty=25,
            sold_qty=35,
            unit=Material.M,
            price_per_unit=Decimal('50.00'),
            location='Warehouse A',
            status=Material.ACTIVE
        )
        self.assertEqual(mat.available_qty, 40)

    def test_available_qty_when_exhausted(self):
        """available_qty is 0 when all units are reserved or sold."""
        mat = Material.objects.create(
            seller=self.seller,
            category=self.category,
            name='GI Pipe 2 inch',
            condition=Material.USED,
            quantity=50,
            reserved_qty=30,
            sold_qty=20,
            unit=Material.M,
            price_per_unit=Decimal('80.00'),
            location='Site B',
            status=Material.ACTIVE
        )
        self.assertEqual(mat.available_qty, 0)

    def test_material_string_representation(self):
        mat = Material.objects.create(
            seller=self.seller,
            category=self.category,
            name='Copper Fittings',
            condition=Material.NEW,
            quantity=10,
            unit=Material.PCS,
            price_per_unit=Decimal('120.00'),
            location='Site C',
            status=Material.ACTIVE
        )
        self.assertIn('Copper Fittings', str(mat))
        self.assertIn('mat_seller', str(mat))


    def test_seller_cannot_reduce_quantity_below_stock_commitments(self):
        material = Material.objects.create(
            seller=self.seller, category=self.category, name='Steel pipe',
            description='Surplus pipe', condition=Material.NEW, quantity=15,
            reserved_qty=5, sold_qty=7, unit=Material.M, price_per_unit=30,
            location='Warehouse',
        )
        self.client.force_login(self.seller)
        response = self.client.post(reverse('materials:seller_edit_listing', args=[material.pk]), {
            'name': material.name, 'category': self.category.pk, 'description': material.description,
            'condition': material.condition, 'quantity': 11, 'unit': material.unit,
            'price_per_unit': material.price_per_unit, 'location': material.location,
        })
        self.assertFormError(response.context['form'], 'quantity', 'Quantity must be at least 12.')
        material.refresh_from_db()
        self.assertEqual(material.quantity, 15)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Material.objects.filter(pk=material.pk).update(quantity=11)
