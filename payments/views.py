import hashlib
import hmac
import json
import logging
from razorpay.errors import BadRequestError
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from accounts.decorators import customer_required, seller_required, admin_required
from materials.models import Material
from notifications.utils import send_notification
from reservations.models import Reservation
from reservations.services import release_reserved_stock
from .forms import PaymentForm
from .models import Payment, RefundReview, Transaction
from .razorpay_client import (
    REQUEST_TIMEOUT,
    create_razorpay_order,
    get_razorpay_client,
    is_razorpay_configured,
    to_paise,
    verify_razorpay_signature,
)


logger = logging.getLogger(__name__)


def _expire_if_needed(res, material):
    """Expire an overdue active reservation and restore its reserved stock atomically."""
    if res.status == Reservation.ACTIVE and res.is_expired:
        release_reserved_stock(res, material, Reservation.EXPIRED)
        return True
    return False


def _finalize_successful_payment(res, material, payment, customer):
    """
    Mark payment & reservation complete, move reserved stock to sold_qty,
    create immutable Transaction record, and notify both buyer and seller.
    Must be called inside transaction.atomic() with locked rows.
    """
    now = timezone.now()
    payment.status = Payment.SUCCESS
    if not payment.paid_at:
        payment.paid_at = now
    payment.save()

    res.status = Reservation.COMPLETED
    res.save()

    material.reserved_qty -= res.quantity
    material.sold_qty += res.quantity
    material.save(update_fields=['reserved_qty', 'sold_qty', 'updated_at'])

    Transaction.objects.get_or_create(
        payment=payment,
        defaults={
            'reservation': res,
            'amount': res.total_amount,
            'status': Transaction.COMPLETED,
        }
    )

    ref_code = payment.razorpay_payment_id or str(payment.transaction_id)
    send_notification(
        recipient=customer,
        notification_type='PAYMENT_STATUS',
        title=f'Payment Confirmed (₹{payment.amount})',
        message=f'Your payment for {material.name} (Ref: {ref_code}) is successful! Contact seller for pickup.',
        link=reverse('payments:confirmation', kwargs={'pk': payment.pk})
    )
    send_notification(
        recipient=material.seller,
        notification_type='PAYMENT_STATUS',
        title=f'Payment Received: ₹{payment.amount}',
        message=f'Customer {customer.username} paid ₹{payment.amount} for {res.quantity} {material.unit} of {material.name} via {payment.get_method_display()}.',
        link=reverse('reservations:detail', kwargs={'pk': res.pk})
    )


def _extract_payload(request):
    """Read parameters from either JSON request body or form-encoded POST data."""
    if request.content_type and 'application/json' in request.content_type:
        try:
            payload = json.loads(request.body.decode('utf-8') or '{}')
            return payload if isinstance(payload, dict) else {}
        except (ValueError, UnicodeDecodeError):
            return {}
    return request.POST


@customer_required
def initiate_payment(request, reservation_pk):
    """Checkout page supporting Razorpay online checkout and Cash on Collection."""
    reservation = get_object_or_404(
        Reservation.objects.select_related('material', 'material__seller'),
        pk=reservation_pk,
        customer=request.user
    )

    if reservation.status != Reservation.ACTIVE:
        messages.error(request, f'This reservation is already {reservation.get_status_display().lower()}.')
        return redirect('reservations:detail', pk=reservation.pk)

    if hasattr(reservation, 'payment') and reservation.payment.status == Payment.SUCCESS:
        messages.info(request, 'This reservation is already paid for.')
        return redirect('payments:confirmation', pk=reservation.payment.pk)

    if request.method == 'GET':
        payment = getattr(reservation, 'payment', None)
        if reservation.is_expired or (
            payment and (payment.method == Payment.CASH or request.session.get(f'capture_pending_{payment.pk}'))
        ):
            return redirect('reservations:detail', pk=reservation.pk)

    if request.method == 'POST':
        form = PaymentForm(request.POST)
        if form.is_valid():
            method = form.cleaned_data['method']
            if method != Payment.CASH:
                messages.info(request, 'Please complete online payment using the Razorpay Checkout button.')
                return redirect('payments:pay', reservation_pk=reservation.pk)

            with transaction.atomic():
                res = Reservation.objects.select_for_update().get(pk=reservation.pk)
                material = Material.objects.select_for_update().get(pk=res.material.pk)

                if res.status != Reservation.ACTIVE:
                    messages.error(request, f'This reservation is already {res.get_status_display().lower()}.')
                    return redirect('reservations:detail', pk=res.pk)

                if _expire_if_needed(res, material):
                    messages.error(request, 'This reservation has expired and its reserved stock has been released.')
                    return redirect('reservations:detail', pk=res.pk)

                if hasattr(res, 'payment') and res.payment.status == Payment.SUCCESS:
                    messages.info(request, 'This reservation is already paid for.')
                    return redirect('payments:confirmation', pk=res.payment.pk)

                payment, created = Payment.objects.get_or_create(
                    reservation=res,
                    defaults={
                        'customer': request.user,
                        'amount': res.total_amount,
                        'method': Payment.CASH,
                        'status': Payment.PENDING,
                    },
                )
                if payment.method != Payment.CASH:
                    messages.error(request, 'An online checkout already exists for this reservation.')
                    return redirect('payments:pay', reservation_pk=res.pk)
                if created:
                    send_notification(
                        recipient=material.seller,
                        notification_type='PAYMENT_STATUS',
                        title='Cash collection requested',
                        message=f'Confirm receipt after collecting cash for reservation #{res.pk}.',
                        link=reverse('reservations:detail', kwargs={'pk': res.pk}),
                    )

            messages.info(request, 'Cash on Collection requested. The seller will confirm payment after collection.')
            return redirect('reservations:detail', pk=res.pk)
    else:
        form = PaymentForm()

    return render(request, 'payments/pay.html', {
        'reservation': reservation,
        'material': reservation.material,
        'form': form,
        'razorpay_configured': is_razorpay_configured(),
        'razorpay_test_mode': settings.RAZORPAY_KEY_ID.startswith('rzp_test_'),
        'razorpay_currency': settings.RAZORPAY_CURRENCY,
        'online_started': hasattr(reservation, 'payment') and reservation.payment.method == Payment.RAZORPAY,
    })


@seller_required
@require_POST
def confirm_cash_collection(request, reservation_pk):
    with transaction.atomic():
        res = get_object_or_404(
            Reservation.objects.select_for_update(of=('self',)),
            pk=reservation_pk, material__seller=request.user,
        )
        material = Material.objects.select_for_update().get(pk=res.material_id)
        payment = get_object_or_404(Payment, reservation=res, method=Payment.CASH)
        if payment.status == Payment.SUCCESS:
            return redirect('payments:confirmation', pk=payment.pk)
        if res.status != Reservation.ACTIVE or _expire_if_needed(res, material):
            messages.error(request, 'This reservation is no longer available for cash collection.')
            return redirect('reservations:detail', pk=res.pk)

        _finalize_successful_payment(res, material, payment, res.customer)

    messages.success(request, 'Cash collection confirmed.')
    return redirect('payments:confirmation', pk=payment.pk)


@customer_required
@require_POST
def razorpay_create_order(request, reservation_pk):
    """Persist a checkout intent before contacting Razorpay."""
    if not is_razorpay_configured():
        return JsonResponse({'error': 'Razorpay API keys are not configured.'}, status=400)

    with transaction.atomic():
        res = get_object_or_404(
            Reservation.objects.select_for_update(), pk=reservation_pk, customer=request.user,
        )
        material = Material.objects.select_for_update().get(pk=res.material_id)
        if res.status != Reservation.ACTIVE or _expire_if_needed(res, material):
            return JsonResponse({'error': 'This reservation is no longer available.'}, status=409)
        if res.total_amount < 1:
            return JsonResponse({'error': 'Online payments require a minimum amount of ₹1.00.'}, status=400)
        payment, created = Payment.objects.get_or_create(
            reservation=res,
            defaults={
                'customer': request.user,
                'amount': res.total_amount,
                'method': Payment.RAZORPAY,
                'razorpay_currency': settings.RAZORPAY_CURRENCY,
            },
        )
        if payment.method != Payment.RAZORPAY:
            return JsonResponse({'error': 'Cash on Collection was already requested.'}, status=409)

    try:
        with transaction.atomic():
            res = Reservation.objects.select_for_update().get(pk=res.pk)
            payment.refresh_from_db()
            if res.status != Reservation.ACTIVE or res.is_expired:
                return JsonResponse({'error': 'This reservation is no longer available.'}, status=409)
            if not payment.razorpay_order_id:
                order = create_razorpay_order(
                    amount_inr=payment.amount,
                    receipt=_order_receipt(payment),
                    currency=payment.razorpay_currency,
                    notes={'reservation_id': str(res.pk)},
                    recover=not created,
                )
                if order['amount'] != to_paise(payment.amount) or order['currency'] != payment.razorpay_currency:
                    raise ValueError('Razorpay returned an unexpected amount or currency.')
                payment.razorpay_order_id = order['id']
                payment.save(update_fields=['razorpay_order_id', 'updated_at'])
            if payment.status == Payment.FAILED:
                payment.status = Payment.PENDING
                payment.save(update_fields=['status', 'updated_at'])
    except BadRequestError as exc:
        if 'authentication failed' in str(exc).lower():
            return JsonResponse({'error': 'The payment provider rejected the checkout credentials.'}, status=401)
        logger.exception('Razorpay rejected the order for reservation %s', res.pk)
        return JsonResponse({'error': 'Unable to create the payment order.'}, status=500)
    except Exception:
        logger.exception('Could not prepare Razorpay order for reservation %s', res.pk)
        return JsonResponse({'error': 'Online checkout is temporarily unavailable. Please retry.'}, status=500)

    return JsonResponse({
        'order_id': payment.razorpay_order_id,
        'amount': to_paise(payment.amount),
        'currency': payment.razorpay_currency,
        'key_id': settings.RAZORPAY_KEY_ID,
        'description': f'Reservation #{res.pk}: {material.name}',
        'prefill': {
            'name': request.user.get_full_name() or request.user.username,
            'email': request.user.email or '',
            'contact': request.user.phone or '',
        },
    })


def _order_receipt(payment):
    return f'bc_{payment.transaction_id.hex}'


def _matching_payment(order_id):
    payment = Payment.objects.filter(razorpay_order_id=order_id).first()
    if payment:
        return payment

    # Recover an order accepted before the local order ID could be saved, or a legacy retry.
    order = get_razorpay_client().order.fetch(order_id, timeout=REQUEST_TIMEOUT)
    notes = order.get('notes')
    reservation_id = notes.get('reservation_id') if isinstance(notes, dict) else None
    if not str(reservation_id).isdigit():
        return None
    payment = Payment.objects.filter(reservation_id=reservation_id).first()
    if payment:
        legacy_receipt = f'bc_res_{payment.reservation_id}_{payment.transaction_id.hex[:8]}'
        if order.get('receipt') in (_order_receipt(payment), legacy_receipt):
            return payment
    return None


@transaction.atomic
def _reconcile_capture(payment, captured):
    """Apply a verified capture once, or record it for an operator refund."""
    res = Reservation.objects.select_for_update().get(pk=payment.reservation_id)
    material = Material.objects.select_for_update().get(pk=res.material_id)
    payment.refresh_from_db()
    payment_id = captured['id']
    if payment.status == Payment.SUCCESS and payment.razorpay_payment_id == payment_id:
        return 'success', payment
    if RefundReview.objects.filter(razorpay_payment_id=payment_id).exists():
        return 'refund_review', payment

    _expire_if_needed(res, material)
    if payment.method != Payment.RAZORPAY or payment.status == Payment.SUCCESS:
        reason = 'Another payment method or capture already applies to this reservation.'
    elif res.status != Reservation.ACTIVE:
        reason = f'Reservation is {res.get_status_display().lower()}.'
    elif captured['amount'] != to_paise(payment.amount) or captured['currency'] != payment.razorpay_currency:
        reason = 'The captured amount or currency differs from the checkout.'
    else:
        payment.razorpay_order_id = captured['order_id']
        payment.razorpay_payment_id = payment_id
        _finalize_successful_payment(res, material, payment, res.customer)
        return 'success', payment

    RefundReview.objects.create(
        payment=payment,
        razorpay_payment_id=payment_id,
        amount_subunits=captured['amount'],
        currency=captured['currency'],
        reason=reason,
    )
    send_notification(
        recipient=res.customer,
        notification_type='PAYMENT_STATUS',
        title='Online payment awaiting refund review',
        message=f'A payment for reservation #{res.pk} could not be applied and is awaiting refund review.',
        link=reverse('reservations:detail', kwargs={'pk': res.pk}),
    )
    if payment.method == Payment.RAZORPAY and payment.status != Payment.SUCCESS and res.status != Reservation.ACTIVE:
        payment.status = Payment.REFUND_REVIEW
        payment.save(update_fields=['status', 'updated_at'])
    return 'refund_review', payment


@customer_required
@require_POST
def razorpay_verify_payment(request):
    if not is_razorpay_configured():
        return JsonResponse({'error': 'Razorpay API keys are not configured.'}, status=400)
    data = _extract_payload(request)
    order_id, payment_id, signature = (
        data.get(key) for key in ('razorpay_order_id', 'razorpay_payment_id', 'razorpay_signature')
    )
    if not all(isinstance(value, str) and value for value in (order_id, payment_id, signature)):
        return JsonResponse({'error': 'Incomplete Razorpay payment response.'}, status=400)
    if not verify_razorpay_signature(order_id, payment_id, signature):
        return JsonResponse({'error': 'Payment signature verification failed.'}, status=400)

    try:
        payment = _matching_payment(order_id)
        if not payment or payment.customer_id != request.user.pk:
            return JsonResponse({'error': 'Matching payment order not found.'}, status=404)
        captured = get_razorpay_client().payment.fetch(payment_id, timeout=REQUEST_TIMEOUT)
    except Exception:
        logger.exception('Unable to verify Razorpay capture for order %s', order_id)
        return JsonResponse({'error': 'Payment confirmation is temporarily unavailable.'}, status=502)
    if captured.get('order_id') != order_id or captured.get('id') != payment_id:
        return JsonResponse({'error': 'Razorpay payment does not match this order.'}, status=400)
    if captured.get('status') == 'failed':
        return JsonResponse({'error': 'Payment failed. You can retry checkout.'}, status=400)
    if captured.get('status') != 'captured':
        request.session[f'capture_pending_{payment.pk}'] = True
        return JsonResponse({'redirect_url': reverse('reservations:detail', args=[payment.reservation_id]), 'status': 'pending', 'error': 'Payment capture is pending. Check your reservation shortly.'}, status=202)

    status, payment = _reconcile_capture(payment, captured)
    if status == 'refund_review':
        return JsonResponse({'status': status, 'error': 'Payment was received and is awaiting refund review.'}, status=409)
    return JsonResponse({
        'status': status,
        'redirect_url': reverse('payments:confirmation', kwargs={'pk': payment.pk}),
    })


@csrf_exempt
@require_POST
def razorpay_webhook(request):
    secret = settings.RAZORPAY_WEBHOOK_SECRET
    if not secret:
        return JsonResponse({'error': 'Razorpay webhook is not configured.'}, status=503)
    signature = request.headers.get('X-Razorpay-Signature', '')
    expected = hmac.new(secret.encode(), request.body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected.encode(), signature.encode()):
        return JsonResponse({'error': 'Invalid webhook signature.'}, status=400)

    data = _extract_payload(request)
    if data.get('event') != 'payment.captured':
        return JsonResponse({'status': 'ignored'})
    try:
        captured = data['payload']['payment']['entity']
        if captured['status'] != 'captured' or not captured['order_id']:
            return JsonResponse({'status': 'ignored'})
        if not isinstance(captured['amount'], int) or not captured['id'] or not captured['currency']:
            raise ValueError('Invalid capture data.')
    except (KeyError, TypeError, ValueError):
        return JsonResponse({'error': 'Invalid capture payload.'}, status=400)

    try:
        payment = _matching_payment(captured['order_id'])
    except Exception:
        logger.exception('Unable to look up Razorpay webhook order %s', captured['order_id'])
        return JsonResponse({'error': 'Razorpay order lookup is temporarily unavailable.'}, status=502)
    if not payment:
        logger.warning('Unmatched Razorpay capture for order %s', captured['order_id'])
        return JsonResponse({'status': 'ignored'})
    status, _ = _reconcile_capture(payment, captured)
    return JsonResponse({'status': status})


@login_required
def payment_confirmation(request, pk):
    """Printable payment confirmation receipt."""
    payment = get_object_or_404(
        Payment.objects.select_related('reservation', 'reservation__material', 'reservation__material__seller', 'customer'),
        pk=pk
    )

    if not (request.user == payment.customer or request.user == payment.reservation.material.seller or request.user.role == 'ADMIN'):
        return render(request, '403.html', status=403)

    if payment.status != Payment.SUCCESS:
        return redirect('reservations:detail', pk=payment.reservation_id)

    return render(request, 'payments/confirmation.html', {
        'payment': payment,
        'reservation': payment.reservation,
        'material': payment.reservation.material,
    })


@customer_required
def customer_payment_history(request):
    """Customer views their payment records."""
    payments_qs = Payment.objects.filter(customer=request.user).select_related(
        'reservation', 'reservation__material'
    )

    status_filter = request.GET.get('status')
    if status_filter:
        payments_qs = payments_qs.filter(status=status_filter)

    paginator = Paginator(payments_qs, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'payments/history.html', {
        'page_obj': page_obj,
        'view_mode': 'customer',
        'current_status': status_filter,
    })


@seller_required
def seller_payments(request):
    """Seller views payments received for their materials."""
    payments_qs = Payment.objects.filter(
        reservation__material__seller=request.user
    ).select_related('reservation', 'reservation__material', 'customer')

    status_filter = request.GET.get('status')
    if status_filter:
        payments_qs = payments_qs.filter(status=status_filter)

    paginator = Paginator(payments_qs, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'payments/history.html', {
        'page_obj': page_obj,
        'view_mode': 'seller',
        'current_status': status_filter,
    })


@admin_required
def admin_payments(request):
    """Admin monitors all transactions across the platform."""
    payments_qs = Payment.objects.all().select_related(
        'reservation', 'reservation__material', 'reservation__material__seller', 'customer'
    )

    status_filter = request.GET.get('status')
    if status_filter:
        payments_qs = payments_qs.filter(status=status_filter)

    paginator = Paginator(payments_qs, 15)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'payments/history.html', {
        'page_obj': page_obj,
        'view_mode': 'admin',
        'current_status': status_filter,
    })
