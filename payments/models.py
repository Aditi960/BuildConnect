import uuid
from django.db import models
from django.conf import settings


class Payment(models.Model):
    RAZORPAY = 'RAZORPAY'
    UPI = 'UPI'
    CARD = 'CARD'
    CASH = 'CASH'
    METHOD_CHOICES = [
        (RAZORPAY, 'Razorpay (UPI / Card / NetBanking)'),
        (UPI, 'UPI'),
        (CARD, 'Credit / Debit Card'),
        (CASH, 'Cash on Collection'),
    ]

    PENDING = 'PENDING'
    SUCCESS = 'SUCCESS'
    FAILED = 'FAILED'
    VOID = 'VOID'
    REFUND_REVIEW = 'REFUND'
    REFUNDED = 'REFUNDED'
    STATUS_CHOICES = [
        (PENDING, 'Pending'),
        (SUCCESS, 'Success'),
        (FAILED, 'Failed'),
        (VOID, 'Closed without payment'),
        (REFUND_REVIEW, 'Awaiting refund review'),
        (REFUNDED, 'Refunded'),
    ]

    reservation = models.OneToOneField(
        'reservations.Reservation',
        on_delete=models.CASCADE,
        related_name='payment'
    )
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='payments'
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    method = models.CharField(max_length=15, choices=METHOD_CHOICES)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=PENDING)
    transaction_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    razorpay_currency = models.CharField(max_length=3, default='INR')
    razorpay_order_id = models.CharField(max_length=100, blank=True, null=True, db_index=True)
    razorpay_payment_id = models.CharField(max_length=100, blank=True, null=True)
    razorpay_signature = models.CharField(max_length=255, blank=True, null=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Payment {self.transaction_id} [{self.status}]"


class Transaction(models.Model):
    """Immutable record created on successful payment."""
    COMPLETED = 'COMPLETED'
    REFUNDED = 'REFUNDED'
    STATUS_CHOICES = [
        (COMPLETED, 'Completed'),
        (REFUNDED, 'Refunded'),
    ]

    payment = models.OneToOneField(
        Payment,
        on_delete=models.CASCADE,
        related_name='transaction'
    )
    reservation = models.OneToOneField(
        'reservations.Reservation',
        on_delete=models.CASCADE,
        related_name='transaction'
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=COMPLETED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Transaction #{self.pk} for Reservation #{self.reservation.pk}"


class RefundReview(models.Model):
    """A captured Razorpay payment that could not be applied to a reservation."""

    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name='refund_reviews')
    razorpay_payment_id = models.CharField(max_length=100, unique=True)
    amount_subunits = models.PositiveBigIntegerField()
    currency = models.CharField(max_length=3)
    reason = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)
    refund_reference = models.CharField(max_length=100, blank=True)
