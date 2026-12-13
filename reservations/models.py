from django.db import models
from django.conf import settings
from django.utils import timezone
from datetime import timedelta


def default_expiry():
    return timezone.now() + timedelta(hours=48)


class ReservationQuerySet(models.QuerySet):
    def expiring_soon(self):
        now = timezone.now()
        return self.filter(status=Reservation.ACTIVE, expires_at__gt=now,
                           expires_at__lte=now + timedelta(hours=24)).order_by('expires_at', 'pk')

    def awaiting_cash(self):
        from payments.models import Payment
        return self.filter(status=Reservation.ACTIVE, expires_at__gt=timezone.now(),
                           payment__method=Payment.CASH, payment__status=Payment.PENDING)


class Reservation(models.Model):
    objects = ReservationQuerySet.as_manager()

    ACTIVE = 'ACTIVE'
    COMPLETED = 'COMPLETED'
    CANCELLED = 'CANCELLED'
    EXPIRED = 'EXPIRED'
    STATUS_CHOICES = [
        (ACTIVE, 'Active'),
        (COMPLETED, 'Completed'),
        (CANCELLED, 'Cancelled'),
        (EXPIRED, 'Expired'),
    ]

    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='reservations'
    )
    material = models.ForeignKey(
        'materials.Material',
        on_delete=models.CASCADE,
        related_name='reservations'
    )
    offer = models.OneToOneField(
        'offers.Offer',
        on_delete=models.CASCADE,
        null=True, blank=True,
        related_name='reservation'
    )
    purchase_token = models.UUIDField(null=True, blank=True, unique=True, editable=False)
    quantity = models.PositiveIntegerField()
    agreed_price = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(default=default_expiry)

    class Meta:
        ordering = ['-created_at']

    @property
    def total_amount(self):
        return self.quantity * self.agreed_price

    @property
    def is_expired(self):
        return timezone.now() >= self.expires_at

    def __str__(self):
        return f"Reservation #{self.pk} by {self.customer.username} [{self.status}]"
