from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.db.models import F, Q
from django.conf import settings


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(unique=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=50, default='🧱')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']
        verbose_name_plural = 'Categories'

    def __str__(self):
        return self.name


class Material(models.Model):
    # Condition choices
    NEW = 'NEW'
    LIKE_NEW = 'LIKE_NEW'
    USED = 'USED'
    DAMAGED = 'DAMAGED'
    CONDITION_CHOICES = [
        (NEW, 'New'),
        (LIKE_NEW, 'Like New'),
        (USED, 'Used'),
        (DAMAGED, 'Damaged but Usable'),
    ]

    # Unit choices
    PCS = 'pcs'
    KG = 'kg'
    SQ_FT = 'sq_ft'
    M = 'm'
    BAG = 'bag'
    UNIT_CHOICES = [
        (PCS, 'Pieces (pcs)'),
        (KG, 'Kilograms (kg)'),
        (SQ_FT, 'Square Feet (sq ft)'),
        (M, 'Metres (m)'),
        (BAG, 'Bags (bag)'),
    ]

    # Status choices
    ACTIVE = 'ACTIVE'
    INACTIVE = 'INACTIVE'
    STATUS_CHOICES = [
        (ACTIVE, 'Active'),
        (INACTIVE, 'Inactive'),
    ]

    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='listings',
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='materials',
    )
    name = models.CharField(max_length=200)
    description = models.TextField()
    condition = models.CharField(max_length=10, choices=CONDITION_CHOICES)
    quantity = models.PositiveIntegerField()
    reserved_qty = models.PositiveIntegerField(default=0)
    sold_qty = models.PositiveIntegerField(default=0)
    unit = models.CharField(max_length=10, choices=UNIT_CHOICES)
    pricing = models.CharField(max_length=12, choices=[("fixed", "Fixed price"), ("negotiable", "Negotiable price")], default="negotiable")
    price_per_unit = models.DecimalField(max_digits=10, decimal_places=2)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True, validators=[MinValueValidator(-90), MaxValueValidator(90)])
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True, validators=[MinValueValidator(-180), MaxValueValidator(180)])
    location = models.CharField(max_length=200)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity__gte=F('reserved_qty') + F('sold_qty')),
                name='material_quantity_covers_committed_stock',
            ),
        ]
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', 'category']),
            models.Index(fields=['seller']),
        ]

    @property
    def available_qty(self):
        return self.quantity - self.reserved_qty - self.sold_qty

    def __str__(self):
        return f"{self.name} ({self.seller.username})"


class MaterialImage(models.Model):
    material = models.ForeignKey(
        Material,
        on_delete=models.CASCADE,
        related_name='images',
    )
    image = models.ImageField(upload_to='materials/')
    caption = models.CharField(max_length=200, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Image for {self.material.name}"
