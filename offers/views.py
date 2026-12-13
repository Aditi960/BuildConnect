from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.urls import reverse

from accounts.decorators import customer_required, seller_required
from materials.models import Material
from notifications.utils import send_notification
from .models import Offer
from .forms import OfferForm, CounterOfferForm


@login_required
def offer_index_redirect(request):
    """Redirect to role-appropriate offer list."""
    if request.user.role == 'SELLER':
        return redirect('offers:list_seller')
    return redirect('offers:list_customer')


@customer_required
def submit_offer(request, material_pk):
    """Customer submits an offer on a material listing."""
    material = get_object_or_404(Material, pk=material_pk)

    if material.pricing == "fixed":
        messages.info(request, "This seller accepts the listed price only.")
        return redirect("materials:detail", pk=material.pk)

    if material.status != Material.ACTIVE:
        messages.error(request, 'This listing is no longer active.')
        return redirect('materials:detail', pk=material.pk)

    if material.seller == request.user:
        messages.error(request, 'You cannot submit an offer on your own listing.')
        return redirect('materials:detail', pk=material.pk)

    if material.available_qty <= 0:
        messages.error(request, 'This item is currently out of stock.')
        return redirect('materials:detail', pk=material.pk)

    # Check for existing pending offer by this customer
    existing_pending = Offer.objects.filter(
        material=material,
        buyer=request.user,
        status__in=[Offer.PENDING, Offer.COUNTERED]
    ).first()
    if existing_pending:
        messages.info(request, 'You already have an active offer on this item.')
        return redirect('offers:detail', pk=existing_pending.pk)

    if request.method == 'POST':
        form = OfferForm(request.POST, material=material)
        if form.is_valid():
            offer = form.save(commit=False)
            offer.material = material
            offer.buyer = request.user
            offer.seller = material.seller
            offer.status = Offer.PENDING
            offer.save()

            # Notify seller
            send_notification(
                recipient=material.seller,
                notification_type='NEW_OFFER',
                title=f'New Offer on {material.name}',
                message=f'{request.user.username} offered ₹{offer.offered_price}/{material.unit} for {offer.quantity} {material.unit}.',
                link=reverse('offers:detail', kwargs={'pk': offer.pk})
            )

            messages.success(request, 'Your offer has been submitted to the seller!')
            return redirect('offers:detail', pk=offer.pk)
    else:
        # Prepopulate with listed price and available quantity
        form = OfferForm(material=material, initial={
            'offered_price': material.price_per_unit,
            'quantity': 1,
        })

    return render(request, 'offers/submit.html', {
        'material': material,
        'form': form,
    })


@customer_required
def offer_list_customer(request):
    """Customer views their submitted offers."""
    offers_qs = Offer.objects.filter(buyer=request.user).select_related('material', 'seller')

    status_filter = request.GET.get('status')
    if status_filter:
        offers_qs = offers_qs.filter(status=status_filter)

    paginator = Paginator(offers_qs, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'offers/list.html', {
        'page_obj': page_obj,
        'view_mode': 'customer',
        'current_status': status_filter,
    })


@seller_required
def offer_list_seller(request):
    """Seller views received offers on their listings."""
    offers_qs = Offer.objects.filter(seller=request.user).select_related('material', 'buyer')

    status_filter = request.GET.get('status')
    if status_filter:
        offers_qs = offers_qs.filter(status=status_filter)

    paginator = Paginator(offers_qs, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'offers/list.html', {
        'page_obj': page_obj,
        'view_mode': 'seller',
        'current_status': status_filter,
    })


@login_required
def offer_detail(request, pk):
    """View details and timeline of a specific offer."""
    offer = get_object_or_404(Offer.objects.select_related('material', 'buyer', 'seller'), pk=pk)

    # Permission check: must be buyer, seller, or admin
    if not (request.user == offer.buyer or request.user == offer.seller or request.user.role == 'ADMIN'):
        return render(request, '403.html', status=403)

    counter_form = CounterOfferForm()
    has_reservation = hasattr(offer, 'reservation')

    return render(request, 'offers/detail.html', {
        'offer': offer,
        'counter_form': counter_form,
        'has_reservation': has_reservation,
    })


@seller_required
def respond_offer(request, pk):
    """Seller accepts, rejects, or counters a customer offer."""
    offer = get_object_or_404(Offer, pk=pk, seller=request.user)

    if request.method != 'POST':
        return redirect('offers:detail', pk=offer.pk)

    if offer.status != Offer.PENDING:
        messages.error(request, 'This offer has already been resolved.')
        return redirect('offers:detail', pk=offer.pk)

    action = request.POST.get('action')

    if action == 'accept':
        # Accept offer
        with transaction.atomic():
            offer.status = Offer.ACCEPTED
            offer.save()

            send_notification(
                recipient=offer.buyer,
                notification_type='OFFER_RESPONSE',
                title=f'Offer Accepted for {offer.material.name}!',
                message=f'Seller {request.user.username} accepted your offer of ₹{offer.offered_price}/{offer.material.unit}. You can now reserve stock!',
                link=reverse('reservations:create', kwargs={'offer_pk': offer.pk})
            )

        messages.success(request, f'Offer accepted! The customer has been notified to confirm reservation.')
        return redirect('offers:detail', pk=offer.pk)

    elif action == 'reject':
        with transaction.atomic():
            offer.status = Offer.REJECTED
            offer.save()

            send_notification(
                recipient=offer.buyer,
                notification_type='OFFER_RESPONSE',
                title=f'Offer Declined for {offer.material.name}',
                message=f'Seller {request.user.username} declined your offer of ₹{offer.offered_price}/{offer.material.unit}.',
                link=reverse('offers:detail', kwargs={'pk': offer.pk})
            )

        messages.info(request, 'Offer rejected.')
        return redirect('offers:detail', pk=offer.pk)

    elif action == 'counter':
        counter_form = CounterOfferForm(request.POST)
        if counter_form.is_valid():
            with transaction.atomic():
                offer.counter_price = counter_form.cleaned_data['counter_price']
                offer.seller_message = counter_form.cleaned_data['seller_message']
                offer.status = Offer.COUNTERED
                offer.save()

                send_notification(
                    recipient=offer.buyer,
                    notification_type='OFFER_RESPONSE',
                    title=f'Counter-Offer on {offer.material.name}',
                    message=f'Seller {request.user.username} countered with ₹{offer.counter_price}/{offer.material.unit}.',
                    link=reverse('offers:detail', kwargs={'pk': offer.pk})
                )

            messages.success(request, f'Counter-offer of ₹{offer.counter_price} sent to customer.')
        else:
            messages.error(request, 'Please provide a valid counter price.')
        return redirect('offers:detail', pk=offer.pk)

    return redirect('offers:detail', pk=offer.pk)


@customer_required
def customer_respond_counter(request, pk):
    """Customer accepts or rejects the seller's counter-offer."""
    offer = get_object_or_404(Offer, pk=pk, buyer=request.user)

    if request.method != 'POST':
        return redirect('offers:detail', pk=offer.pk)

    if offer.status != Offer.COUNTERED:
        messages.error(request, 'This counter-offer is no longer active.')
        return redirect('offers:detail', pk=offer.pk)

    action = request.POST.get('action')

    if action == 'accept_counter':
        with transaction.atomic():
            offer.status = Offer.ACCEPTED
            offer.save()

            send_notification(
                recipient=offer.seller,
                notification_type='OFFER_RESPONSE',
                title=f'Counter-Offer Accepted for {offer.material.name}!',
                message=f'{request.user.username} accepted your counter price of ₹{offer.counter_price}/{offer.material.unit}.',
                link=reverse('offers:detail', kwargs={'pk': offer.pk})
            )

        messages.success(request, 'Counter-offer accepted! You can now reserve the materials.')
        return redirect('reservations:create', offer_pk=offer.pk)

    elif action == 'reject_counter':
        with transaction.atomic():
            offer.status = Offer.REJECTED
            offer.save()

            send_notification(
                recipient=offer.seller,
                notification_type='OFFER_RESPONSE',
                title=f'Counter-Offer Declined for {offer.material.name}',
                message=f'{request.user.username} declined your counter price of ₹{offer.counter_price}.',
                link=reverse('offers:detail', kwargs={'pk': offer.pk})
            )

        messages.info(request, 'Counter-offer rejected.')
        return redirect('offers:detail', pk=offer.pk)

    return redirect('offers:detail', pk=offer.pk)
