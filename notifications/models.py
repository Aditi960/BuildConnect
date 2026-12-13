from django.db import models
from django.conf import settings


class Notification(models.Model):
    NEW_OFFER = 'NEW_OFFER'
    OFFER_RESPONSE = 'OFFER_RESPONSE'
    RESERVATION_CONFIRMED = 'RESERVATION_CONFIRMED'
    RESERVATION_CANCELLED = 'RESERVATION_CANCELLED'
    PAYMENT_STATUS = 'PAYMENT_STATUS'
    LISTING_DEACTIVATED = 'LISTING_DEACTIVATED'
    LISTING_REPORTED = 'LISTING_REPORTED'

    TYPE_CHOICES = [
        (NEW_OFFER, 'New Offer'),
        (OFFER_RESPONSE, 'Offer Response'),
        (RESERVATION_CONFIRMED, 'Reservation Confirmed'),
        (RESERVATION_CANCELLED, 'Reservation Cancelled'),
        (PAYMENT_STATUS, 'Payment Status'),
        (LISTING_DEACTIVATED, 'Listing Deactivated'),
        (LISTING_REPORTED, 'Listing Reported'),
    ]

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications'
    )
    notification_type = models.CharField(max_length=30, choices=TYPE_CHOICES)
    title = models.CharField(max_length=200)
    message = models.TextField()
    link = models.CharField(max_length=500, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Notification for {self.recipient.username}: {self.title}"
