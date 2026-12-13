from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.urls import reverse

from accounts.decorators import customer_required, seller_required, admin_required
from notifications.utils import send_notification
from payments.models import Transaction
from .models import Review
from .forms import ReviewForm


@customer_required
def submit_review(request, transaction_pk):
    """
    Customer submits a review for a completed transaction.
    Enforces strict 1 review per transaction constraint.
    """
    txn = get_object_or_404(
        Transaction.objects.select_related('reservation', 'reservation__material', 'reservation__material__seller'),
        pk=transaction_pk,
        reservation__customer=request.user
    )

    if hasattr(txn, 'review'):
        messages.info(request, 'You have already submitted a review for this transaction.')
        return redirect('reservations:detail', pk=txn.reservation.pk)

    if request.method == 'POST':
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.reviewer = request.user
            review.seller = txn.reservation.material.seller
            review.transaction = txn
            review.save()

            # Notify seller
            send_notification(
                recipient=review.seller,
                notification_type='OFFER_RESPONSE',
                title=f'New {review.rating}★ Review from {request.user.username}',
                message=f'{request.user.username} left a review for {txn.reservation.material.name}: "{review.comment[:60]}..."',
                link=reverse('reviews:seller_list')
            )

            messages.success(request, 'Thank you! Your review and rating have been posted.')
            return redirect('reservations:detail', pk=txn.reservation.pk)
    else:
        form = ReviewForm()

    return render(request, 'reviews/form.html', {
        'form': form,
        'transaction': txn,
        'material': txn.reservation.material,
        'seller': txn.reservation.material.seller,
    })


@seller_required
def seller_reviews(request):
    """Seller views reviews received from customers."""
    reviews_qs = Review.objects.filter(seller=request.user, is_hidden=False).select_related(
        'reviewer', 'transaction', 'transaction__reservation__material'
    )

    paginator = Paginator(reviews_qs, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    # Calculate average rating
    all_revs = Review.objects.filter(seller=request.user, is_hidden=False)
    if all_revs.exists():
        avg_rating = round(sum(r.rating for r in all_revs) / all_revs.count(), 1)
    else:
        avg_rating = None

    return render(request, 'reviews/list.html', {
        'reviews': page_obj,
        'page_obj': page_obj,
        'view_mode': 'seller',
        'avg_rating': avg_rating,
        'total_reviews': all_revs.count(),
    })


@admin_required
def admin_reviews(request):
    """Admin views and moderates all reviews across the platform."""
    reviews_qs = Review.objects.all().select_related(
        'reviewer', 'seller', 'transaction', 'transaction__reservation__material'
    )

    paginator = Paginator(reviews_qs, 15)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'reviews/list.html', {
        'reviews': page_obj,
        'page_obj': page_obj,
        'view_mode': 'admin',
    })


@admin_required
def toggle_review_visibility(request, pk):
    """Admin toggles visibility of an inappropriate review."""
    review = get_object_or_404(Review, pk=pk)
    if request.method == 'POST':
        review.is_hidden = not review.is_hidden
        review.save()
        status_str = 'hidden' if review.is_hidden else 'restored to visible'
        messages.info(request, f'Review #{review.pk} has been {status_str}.')
    return redirect('reviews:admin_list')
