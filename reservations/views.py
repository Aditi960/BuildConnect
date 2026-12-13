import uuid

from django import forms
from django.core import signing
from django.db.models import F
from django.views.decorators.http import require_http_methods
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from accounts.decorators import customer_required, seller_required, admin_required
from materials.models import Material
from notifications.utils import send_notification
from offers.models import Offer
from .models import Reservation
from .services import release_reserved_stock


@login_required
def reservation_index_redirect(request):
    """Redirect to role-appropriate reservation list."""
    if request.user.role == 'ADMIN':
        return redirect('reservations:list_admin')
    elif request.user.role == 'SELLER':
        return redirect('reservations:list_seller')
    return redirect('reservations:list_customer')


class PurchaseQuantity(forms.Form):
    quantity = forms.IntegerField(min_value=1)


@customer_required
@require_http_methods(["GET", "POST"])
def buy_now(request, material_pk):
    material = get_object_or_404(Material, pk=material_pk)
    if request.method == "GET":
        form = PurchaseQuantity(request.GET)
        if not form.is_valid():
            messages.error(request, "Enter a whole quantity of at least one.")
        elif material.status == Material.ACTIVE and form.cleaned_data["quantity"] <= material.available_qty:
            quantity = form.cleaned_data["quantity"]
            token = signing.dumps([request.user.pk, material.pk, quantity, str(material.price_per_unit), uuid.uuid4().hex], salt="buy-now")
            return render(request, "reservations/buy_review.html", {
                "material": material, "quantity": quantity, "total": material.price_per_unit * quantity, "token": token,
            })
        else:
            messages.error(request, "The requested quantity is no longer available.")
        return redirect("materials:detail", pk=material.pk)

    try:
        buyer, listing, quantity, price, token = signing.loads(request.POST.get("token", ""), salt="buy-now", max_age=3600)
    except signing.BadSignature:
        messages.error(request, "Please review the current price and quantity again.")
        return redirect("materials:detail", pk=material.pk)
    if (buyer, listing) != (request.user.pk, material.pk):
        return render(request, "403.html", status=403)

    with transaction.atomic():
        # Conditional write is atomic on SQLite as well as databases with row locks.
        updated = Material.objects.filter(
            pk=listing, status=Material.ACTIVE, price_per_unit=price,
            quantity__gte=F("reserved_qty") + F("sold_qty") + quantity,
        ).update(reserved_qty=F("reserved_qty") + quantity)
        existing = Reservation.objects.filter(purchase_token=token, customer=request.user).first()
        if existing:
            transaction.set_rollback(True)
            return redirect("payments:pay", existing.pk)
        if not updated:
            messages.error(request, "Price or availability changed. Please review the listing again.")
            return redirect("materials:detail", pk=listing)
        reservation = Reservation.objects.create(customer=request.user, material=material, quantity=quantity,
                                                 agreed_price=price, purchase_token=token)
    return redirect("payments:pay", reservation.pk)


@customer_required
def create_reservation(request, offer_pk):
    """
    Create a reservation for an accepted offer.
    Validates stock availability atomically using select_for_update().
    """
    offer = get_object_or_404(Offer, pk=offer_pk, buyer=request.user)

    if offer.status != Offer.ACCEPTED:
        messages.error(request, 'You can only reserve materials for accepted offers.')
        return redirect('offers:detail', pk=offer.pk)

    if hasattr(offer, 'reservation'):
        messages.info(request, 'A reservation already exists for this offer.')
        return redirect('reservations:detail', pk=offer.reservation.pk)

    if request.method == 'POST':
        with transaction.atomic():
            # Lock the offer and material rows to prevent concurrent duplicate reservations
            locked_offer = Offer.objects.select_for_update().get(pk=offer.pk)
            if locked_offer.status != Offer.ACCEPTED:
                messages.error(request, 'You can only reserve materials for accepted offers.')
                return redirect('offers:detail', pk=locked_offer.pk)

            existing_res = Reservation.objects.filter(offer=locked_offer).first()
            if existing_res:
                messages.info(request, 'A reservation already exists for this offer.')
                return redirect('reservations:detail', pk=existing_res.pk)

            material = Material.objects.select_for_update().get(pk=locked_offer.material.pk)

            # Check available stock
            if material.status != Material.ACTIVE:
                messages.error(request, 'This listing is no longer active.')
                return redirect('offers:detail', pk=locked_offer.pk)
            if material.available_qty < locked_offer.quantity:
                messages.error(
                    request,
                    f'Cannot reserve: only {material.available_qty} {material.unit} currently available.'
                )
                return redirect('offers:detail', pk=locked_offer.pk)

            # Create reservation
            reservation = Reservation.objects.create(
                customer=request.user,
                material=material,
                offer=locked_offer,
                quantity=locked_offer.quantity,
                agreed_price=locked_offer.final_price,
                status=Reservation.ACTIVE
            )

            # Increment reserved stock
            material.reserved_qty += reservation.quantity
            material.save()

            # Notifications
            send_notification(
                recipient=material.seller,
                notification_type='RESERVATION_CONFIRMED',
                title=f'Stock Reserved for {material.name}',
                message=f'{request.user.username} reserved {reservation.quantity} {material.unit} at ₹{reservation.agreed_price}/{material.unit}. Awaiting payment.',
                link=reverse('reservations:detail', kwargs={'pk': reservation.pk})
            )
            send_notification(
                recipient=request.user,
                notification_type='RESERVATION_CONFIRMED',
                title=f'Reservation Confirmed #{reservation.pk}',
                message=f'Your reservation of {reservation.quantity} {material.unit} for {material.name} is confirmed. Please complete payment within 48 hours.',
                link=reverse('reservations:detail', kwargs={'pk': reservation.pk})
            )

        messages.success(request, f'Reservation #{reservation.pk} successfully created! Please complete payment within 48 hours.')
        return redirect('payments:pay', reservation.pk)

    return render(request, 'reservations/confirm_create.html', {
        'offer': offer,
        'material': offer.material,
        'total_amount': offer.quantity * offer.final_price,
    })


@login_required
def reservation_detail(request, pk):
    """View a single reservation's details and payment options."""
    reservation = get_object_or_404(
        Reservation.objects.select_related('material', 'material__seller', 'customer', 'offer'),
        pk=pk
    )

    # Permission check: customer, seller, or admin
    is_customer = (request.user == reservation.customer)
    is_seller = (request.user == reservation.material.seller)
    is_admin = (request.user.role == 'ADMIN')

    if not (is_customer or is_seller or is_admin):
        return render(request, '403.html', status=403)

    has_payment = hasattr(reservation, 'payment')

    return render(request, 'reservations/detail.html', {
        'reservation': reservation,
        'has_payment': has_payment,
        'capture_pending': has_payment and reservation.payment.status == 'PENDING'
        and request.session.get(f'capture_pending_{reservation.payment.pk}', False),
        'is_customer': is_customer,
        'is_seller': is_seller,
        'is_admin': is_admin,
    })


@customer_required
def customer_reservations(request):
    """Customer views all their reservations."""
    res_qs = Reservation.objects.filter(customer=request.user).select_related('material', 'material__seller', 'payment')

    status_filter = request.GET.get('status')
    if status_filter == 'expiring':
        res_qs = res_qs.expiring_soon()
    elif status_filter == 'cash':
        res_qs = res_qs.awaiting_cash()
    elif status_filter:
        res_qs = res_qs.filter(status=status_filter)

    paginator = Paginator(res_qs, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    for res in page_obj:
        payment = getattr(res, 'payment', None)
        res.checking_payment = payment and payment.status == 'PENDING' and request.session.get(
            f'capture_pending_{payment.pk}', False
        )

    return render(request, 'reservations/list.html', {
        'reservations': page_obj,
        'page_obj': page_obj,
        'view_mode': 'customer',
        'current_status': status_filter,
    })


@seller_required
def seller_reservations(request):
    """Seller views reservations on their materials."""
    res_qs = Reservation.objects.filter(material__seller=request.user).select_related('material', 'customer', 'payment')

    status_filter = request.GET.get('status')
    if status_filter == 'expiring':
        res_qs = res_qs.expiring_soon()
    elif status_filter == 'cash':
        res_qs = res_qs.awaiting_cash()
    elif status_filter:
        res_qs = res_qs.filter(status=status_filter)

    paginator = Paginator(res_qs, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'reservations/list.html', {
        'reservations': page_obj,
        'page_obj': page_obj,
        'view_mode': 'seller',
        'current_status': status_filter,
    })


@admin_required
def admin_reservations(request):
    """Admin monitors all platform reservations."""
    res_qs = Reservation.objects.all().select_related('material', 'customer', 'material__seller', 'payment')

    status_filter = request.GET.get('status')
    if status_filter:
        res_qs = res_qs.filter(status=status_filter)

    paginator = Paginator(res_qs, 15)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'reservations/list.html', {
        'reservations': page_obj,
        'page_obj': page_obj,
        'view_mode': 'admin',
        'current_status': status_filter,
    })


@customer_required
def cancel_reservation(request, pk):
    """
    Customer cancels an active reservation before payment.
    Atomically returns reserved quantity back to available stock.
    """
    reservation = get_object_or_404(Reservation, pk=pk, customer=request.user)

    if request.method != 'POST':
        return redirect('reservations:detail', pk=reservation.pk)

    with transaction.atomic():
        reservation = Reservation.objects.select_for_update().get(pk=reservation.pk)
        if reservation.status != Reservation.ACTIVE:
            messages.error(request, 'Only active reservations can be cancelled.')
            return redirect('reservations:detail', pk=reservation.pk)
        if hasattr(reservation, 'payment') and reservation.payment.status == 'SUCCESS':
            messages.error(request, 'Cannot cancel a reservation that has already been paid for.')
            return redirect('reservations:detail', pk=reservation.pk)

        material = Material.objects.select_for_update().get(pk=reservation.material_id)
        release_reserved_stock(reservation, material, Reservation.CANCELLED)

        # Send notifications
        send_notification(
            recipient=material.seller,
            notification_type='RESERVATION_CANCELLED',
            title=f'Reservation #{reservation.pk} Cancelled',
            message=f'Customer {request.user.username} cancelled their reservation for {material.name}. {reservation.quantity} {material.unit} returned to stock.',
            link=reverse('reservations:detail', kwargs={'pk': reservation.pk})
        )
        send_notification(
            recipient=request.user,
            notification_type='RESERVATION_CANCELLED',
            title=f'Reservation #{reservation.pk} Cancelled',
            message=f'Your reservation for {material.name} has been cancelled.',
            link=reverse('reservations:detail', kwargs={'pk': reservation.pk})
        )

    messages.info(request, f'Reservation #{reservation.pk} has been cancelled and stock released.')
    return redirect('reservations:list_customer')
