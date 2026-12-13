from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    ADMIN = 'ADMIN'
    SELLER = 'SELLER'
    CUSTOMER = 'CUSTOMER'

    ROLE_CHOICES = [
        (ADMIN, 'Admin'),
        (SELLER, 'Seller'),
        (CUSTOMER, 'Customer'),
    ]

    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default=CUSTOMER)
    phone = models.CharField(max_length=15, blank=True)
    locality = models.CharField(max_length=100, blank=True)

    def is_admin(self):
        return self.role == self.ADMIN

    def is_seller(self):
        return self.role == self.SELLER

    def is_customer(self):
        return self.role == self.CUSTOMER

    def __str__(self):
        return f"{self.username} ({self.role})"
