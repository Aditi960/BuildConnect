from django.db import models
from django.conf import settings


class Offer(models.Model):
    PENDING = 'PENDING'
    COUNTERED = 'COUNTERED'
    ACCEPTED = 'ACCEPTED'
    REJECTED = 'REJECTED'
    EXPIRED = 'EXPIRED'
    STATUS_CHOICES = [
        (PENDING, 'Pending'),
        (COUNTERED, 'Countered'),
        (ACCEPTED, 'Accepted'),
        (REJECTED, 'Rejected'),
        (EXPIRED, 'Expired'),
    ]

    material = models.ForeignKey(
        'materials.Material',
        on_delete=models.CASCADE,
        related_name='offers'
    )
    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='sent_offers'
    )
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='received_offers'
    )
    offered_price = models.DecimalField(max_digits=10, decimal_places=2)
    counter_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    quantity = models.PositiveIntegerField()
    message = models.TextField(blank=True)
    seller_message = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    @property
    def final_price(self):
        """The agreed price: counter_price if countered+accepted, else offered_price."""
        if self.status == self.ACCEPTED and self.counter_price:
            return self.counter_price
        return self.offered_price

    @property
    def total_offered_amount(self):
        return self.quantity * self.offered_price

    @property
    def total_final_amount(self):
        return self.quantity * self.final_price

    def __str__(self):
        return f"Offer by {self.buyer.username} on {self.material.name} [{self.status}]"
