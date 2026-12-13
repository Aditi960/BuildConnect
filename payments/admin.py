from django.contrib import admin
from django.db import transaction

from reservations.models import Reservation
from .models import Payment, RefundReview, Transaction


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ['transaction_id', 'customer', 'amount', 'method', 'status', 'razorpay_payment_id', 'paid_at']
    list_filter = ['status', 'method', 'created_at']
    search_fields = ['transaction_id', 'razorpay_order_id', 'razorpay_payment_id', 'customer__username']
    readonly_fields = ['transaction_id', 'razorpay_order_id', 'razorpay_payment_id', 'razorpay_signature', 'paid_at', 'created_at', 'updated_at']


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ['id', 'payment', 'reservation', 'amount', 'status', 'created_at']
    list_filter = ['status', 'created_at']
    readonly_fields = ['created_at']


@admin.register(RefundReview)
class RefundReviewAdmin(admin.ModelAdmin):
    list_display = ['razorpay_payment_id', 'payment', 'amount_subunits', 'currency', 'reason', 'refund_reference']
    search_fields = ['razorpay_payment_id', 'refund_reference']
    readonly_fields = ['payment', 'razorpay_payment_id', 'amount_subunits', 'currency', 'reason', 'created_at']

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @transaction.atomic
    def save_model(self, request, obj, form, change):
        Reservation.objects.select_for_update().get(pk=obj.payment.reservation_id)
        super().save_model(request, obj, form, change)
        open_reviews = obj.payment.refund_reviews.filter(refund_reference='').exists()
        Payment.objects.filter(
            pk=obj.payment_id, status__in=[Payment.REFUND_REVIEW, Payment.REFUNDED],
        ).update(status=Payment.REFUND_REVIEW if open_reviews else Payment.REFUNDED)
