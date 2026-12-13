from decimal import Decimal
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Sum, Count, Q
from django.utils.dateparse import parse_date

from accounts.models import User
from accounts.decorators import admin_required, seller_required, customer_required
from materials.models import Material, Category
from offers.models import Offer
from reservations.models import Reservation
from payments.models import Payment, Transaction
from .utils import export_csv


@login_required
def dashboard_redirect(request):
    """Route user to their role-specific dashboard."""
    if request.user.role == User.ADMIN:
        return redirect('reports:admin_dashboard')
    elif request.user.role == User.SELLER:
        return redirect('reports:seller_dashboard')
    else:
        return redirect('reports:customer_dashboard')


# ──────────────────────────────────────────
# DASHBOARDS
# ──────────────────────────────────────────

@admin_required
def admin_dashboard(request):
    """Admin Executive Dashboard with statistical KPIs and Chart.js charts."""
    total_users = User.objects.count()
    sellers_count = User.objects.filter(role=User.SELLER).count()
    customers_count = User.objects.filter(role=User.CUSTOMER).count()
    total_materials = Material.objects.count()
    active_materials = Material.objects.filter(status=Material.ACTIVE).count()
    total_offers = Offer.objects.count()
    active_reservations = Reservation.objects.filter(status=Reservation.ACTIVE).count()
    total_reservations = Reservation.objects.count()
    total_payments = Payment.objects.count()

    total_revenue_val = Payment.objects.filter(status=Payment.SUCCESS).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

    # Category Breakdown for Chart.js
    categories = Category.objects.annotate(material_count=Count('materials'))
    cat_labels = [c.name for c in categories]
    cat_counts = [c.material_count for c in categories]

    # Payment Status Breakdown
    payment_counts = {
        row['status']: row['count']
        for row in Payment.objects.values('status').annotate(count=Count('pk'))
    }

    # Reservation Status Breakdown
    res_active = Reservation.objects.filter(status=Reservation.ACTIVE).count()
    res_completed = Reservation.objects.filter(status=Reservation.COMPLETED).count()
    res_cancelled = Reservation.objects.filter(status=Reservation.CANCELLED).count()
    res_expired = Reservation.objects.filter(status=Reservation.EXPIRED).count()

    return render(request, 'reports/admin_dashboard.html', {
        'total_users': total_users,
        'sellers_count': sellers_count,
        'customers_count': customers_count,
        'total_materials': total_materials,
        'active_materials': active_materials,
        'total_offers': total_offers,
        'active_reservations': active_reservations,
        'total_reservations': total_reservations,
        'total_payments': total_payments,
        'total_revenue': total_revenue_val,
        'cat_labels': cat_labels,
        'cat_counts': cat_counts,
        'payment_labels': [label for _, label in Payment.STATUS_CHOICES],
        'payment_stats': [payment_counts.get(status, 0) for status, _ in Payment.STATUS_CHOICES],
        'reservation_stats': [res_active, res_completed, res_cancelled, res_expired],
    })


@seller_required
def seller_dashboard(request):
    """Seller Operations Dashboard with inventory and sales KPIs."""
    seller = request.user
    my_materials = Material.objects.filter(seller=seller)
    active_listings_count = my_materials.filter(status=Material.ACTIVE).count()
    pending_offers_count = Offer.objects.filter(seller=seller, status=Offer.PENDING).count()
    my_reservations = Reservation.objects.filter(material__seller=seller)
    active_reservations_count = my_reservations.filter(status=Reservation.ACTIVE).count()

    # Revenue from completed payments
    revenue_val = Payment.objects.filter(
        reservation__material__seller=seller,
        status=Payment.SUCCESS
    ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

    recent_reservations = Reservation.objects.filter(
        material__seller=seller
    ).select_related('customer', 'material')[:5]

    recent_payments = Payment.objects.filter(
        reservation__material__seller=seller
    ).select_related('customer', 'reservation__material')[:5]

    return render(request, 'reports/seller_dashboard.html', {
        'active_listings_count': active_listings_count,
        'reply_count': pending_offers_count,
        'expiring_count': my_reservations.expiring_soon().count(),
        'cash_count': my_reservations.awaiting_cash().count(),
        'active_reservations_count': active_reservations_count,
        'total_revenue': revenue_val,
        'recent_reservations': recent_reservations,
        'recent_payments': recent_payments,
    })


@customer_required
def customer_dashboard(request):
    """Customer Personal Dashboard tracking reservations and orders."""
    customer = request.user
    my_reservations = Reservation.objects.filter(customer=customer)
    total_res_count = my_reservations.count()
    active_res_count = my_reservations.filter(status=Reservation.ACTIVE).count()
    completed_res_count = my_reservations.filter(status=Reservation.COMPLETED).count()

    total_spent = Payment.objects.filter(
        customer=customer,
        status=Payment.SUCCESS
    ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

    recent_reservations = my_reservations.select_related('material', 'material__seller')[:5]
    recent_payments = Payment.objects.filter(customer=customer).select_related('reservation__material')[:5]

    return render(request, 'reports/customer_dashboard.html', {
        'total_res_count': total_res_count,
        'reply_count': Offer.objects.filter(buyer=customer, status=Offer.COUNTERED).count(),
        'expiring_count': my_reservations.expiring_soon().count(),
        'cash_count': my_reservations.awaiting_cash().count(),
        'active_res_count': active_res_count,
        'completed_res_count': completed_res_count,
        'total_spent': total_spent,
        'recent_reservations': recent_reservations,
        'recent_payments': recent_payments,
    })


# ──────────────────────────────────────────
# ADMIN REPORTS (with Date Filter & CSV Export)
# ──────────────────────────────────────────

@admin_required
def admin_users_report(request):
    """Admin report of all registered users."""
    users_qs = User.objects.all().order_by('-date_joined')

    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')
    if date_from:
        d = parse_date(date_from)
        if d:
            users_qs = users_qs.filter(date_joined__date__gte=d)
    if date_to:
        d = parse_date(date_to)
        if d:
            users_qs = users_qs.filter(date_joined__date__lte=d)

    role_filter = request.GET.get('role')
    if role_filter:
        users_qs = users_qs.filter(role=role_filter)

    if request.GET.get('export') == 'csv':
        headers = ['ID', 'Username', 'Email', 'Role', 'Phone', 'Locality', 'Is Active', 'Date Joined']
        rows = [[u.id, u.username, u.email, u.role, u.phone, u.locality, u.is_active, u.date_joined.strftime('%Y-%m-%d %H:%M')] for u in users_qs]
        return export_csv('buildconnect_users_report', headers, rows)

    paginator = Paginator(users_qs, 20)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'reports/admin_users_report.html', {
        'page_obj': page_obj,
        'date_from': date_from,
        'date_to': date_to,
        'role_filter': role_filter,
    })


@admin_required
def admin_stock_report(request):
    """Admin report of material inventory: total, reserved, sold, and available."""
    materials_qs = Material.objects.select_related('category', 'seller').all()

    cat_id = request.GET.get('category')
    if cat_id:
        materials_qs = materials_qs.filter(category_id=cat_id)

    condition = request.GET.get('condition')
    if condition:
        materials_qs = materials_qs.filter(condition=condition)

    if request.GET.get('export') == 'csv':
        headers = ['ID', 'Material Name', 'Seller', 'Category', 'Condition', 'Total Stock', 'Reserved Qty', 'Sold Qty', 'Available Qty', 'Unit', 'Price per Unit (₹)', 'Location', 'Status']
        rows = [[
            m.id, m.name, m.seller.username, m.category.name if m.category else 'General',
            m.get_condition_display(), m.quantity, m.reserved_qty, m.sold_qty, m.available_qty,
            m.unit, m.price_per_unit, m.location, m.status
        ] for m in materials_qs]
        return export_csv('buildconnect_stock_report', headers, rows)

    paginator = Paginator(materials_qs, 20)
    page_obj = paginator.get_page(request.GET.get('page'))
    categories = Category.objects.all()

    return render(request, 'reports/admin_stock_report.html', {
        'page_obj': page_obj,
        'categories': categories,
        'selected_category': cat_id,
        'selected_condition': condition,
    })


@admin_required
def admin_sales_report(request):
    """Admin report of completed sales transactions."""
    txns_qs = Transaction.objects.select_related(
        'payment', 'reservation', 'reservation__material', 'reservation__material__seller', 'reservation__customer'
    ).filter(status=Transaction.COMPLETED)

    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')
    if date_from:
        d = parse_date(date_from)
        if d:
            txns_qs = txns_qs.filter(created_at__date__gte=d)
    if date_to:
        d = parse_date(date_to)
        if d:
            txns_qs = txns_qs.filter(created_at__date__lte=d)

    total_sales_amount = txns_qs.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

    if request.GET.get('export') == 'csv':
        headers = ['Txn ID', 'Payment Ref', 'Date', 'Material', 'Seller', 'Buyer', 'Quantity', 'Amount (₹)', 'Status']
        rows = [[
            t.id, t.payment.transaction_id, t.created_at.strftime('%Y-%m-%d %H:%M'),
            t.reservation.material.name, t.reservation.material.seller.username,
            t.reservation.customer.username, f"{t.reservation.quantity} {t.reservation.material.unit}",
            t.amount, t.status
        ] for t in txns_qs]
        return export_csv('buildconnect_sales_report', headers, rows)

    paginator = Paginator(txns_qs, 20)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'reports/admin_sales_report.html', {
        'page_obj': page_obj,
        'total_sales_amount': total_sales_amount,
        'date_from': date_from,
        'date_to': date_to,
    })


@admin_required
def admin_payments_report(request):
    """Admin report of all payment events."""
    payments_qs = Payment.objects.select_related(
        'customer', 'reservation', 'reservation__material', 'reservation__material__seller'
    ).all()

    status_filter = request.GET.get('status')
    if status_filter:
        payments_qs = payments_qs.filter(status=status_filter)

    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')
    if date_from:
        d = parse_date(date_from)
        if d:
            payments_qs = payments_qs.filter(created_at__date__gte=d)
    if date_to:
        d = parse_date(date_to)
        if d:
            payments_qs = payments_qs.filter(created_at__date__lte=d)

    if request.GET.get('export') == 'csv':
        headers = ['Transaction ID', 'Customer', 'Seller', 'Material', 'Amount (₹)', 'Method', 'Status', 'Date']
        rows = [[
            p.transaction_id, p.customer.username, p.reservation.material.seller.username,
            p.reservation.material.name, p.amount, p.get_method_display(), p.status,
            p.created_at.strftime('%Y-%m-%d %H:%M')
        ] for p in payments_qs]
        return export_csv('buildconnect_payments_report', headers, rows)

    paginator = Paginator(payments_qs, 20)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'reports/admin_payments_report.html', {
        'page_obj': page_obj,
        'current_status': status_filter,
        'date_from': date_from,
        'date_to': date_to,
    })


@admin_required
def admin_reservations_report(request):
    """Admin report of all reservations across statuses."""
    res_qs = Reservation.objects.select_related('customer', 'material', 'material__seller').all()

    status_filter = request.GET.get('status')
    if status_filter:
        res_qs = res_qs.filter(status=status_filter)

    if request.GET.get('export') == 'csv':
        headers = ['Reservation ID', 'Customer', 'Seller', 'Material', 'Quantity', 'Unit', 'Agreed Rate (₹)', 'Total (₹)', 'Status', 'Created At', 'Expires At']
        rows = [[
            r.id, r.customer.username, r.material.seller.username, r.material.name,
            r.quantity, r.material.unit, r.agreed_price, r.total_amount, r.status,
            r.created_at.strftime('%Y-%m-%d %H:%M'), r.expires_at.strftime('%Y-%m-%d %H:%M')
        ] for r in res_qs]
        return export_csv('buildconnect_reservations_report', headers, rows)

    paginator = Paginator(res_qs, 20)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'reports/admin_reservations_report.html', {
        'page_obj': page_obj,
        'current_status': status_filter,
    })


@admin_required
def admin_transactions_report(request):
    """Admin report of all Transactions."""
    txns_qs = Transaction.objects.select_related(
        'payment', 'reservation', 'reservation__material', 'reservation__customer'
    ).all()

    if request.GET.get('export') == 'csv':
        headers = ['Transaction ID', 'Payment Ref', 'Material', 'Buyer', 'Amount (₹)', 'Status', 'Date']
        rows = [[
            t.id, t.payment.transaction_id, t.reservation.material.name,
            t.reservation.customer.username, t.amount, t.status,
            t.created_at.strftime('%Y-%m-%d %H:%M')
        ] for t in txns_qs]
        return export_csv('buildconnect_transactions_report', headers, rows)

    paginator = Paginator(txns_qs, 20)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'reports/admin_transactions_report.html', {
        'page_obj': page_obj,
    })


# ──────────────────────────────────────────
# SELLER SUB-REPORTS
# ──────────────────────────────────────────

@seller_required
def seller_stock_report(request):
    """Seller inventory status."""
    materials_qs = Material.objects.filter(seller=request.user)
    return render(request, 'reports/seller_stock_report.html', {'materials': materials_qs})


@seller_required
def seller_sales_report(request):
    """Seller completed sales."""
    txns_qs = Transaction.objects.filter(
        reservation__material__seller=request.user,
        status=Transaction.COMPLETED
    ).select_related('reservation', 'reservation__material', 'reservation__customer')
    total_sales = txns_qs.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    return render(request, 'reports/seller_sales_report.html', {
        'transactions': txns_qs,
        'total_sales': total_sales,
    })


# ──────────────────────────────────────────
# CUSTOMER SUB-REPORTS
# ──────────────────────────────────────────

@customer_required
def customer_purchases_report(request):
    """Customer purchase history."""
    txns_qs = Transaction.objects.filter(
        reservation__customer=request.user,
        status=Transaction.COMPLETED
    ).select_related('reservation', 'reservation__material', 'reservation__material__seller')
    total_spent = txns_qs.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    return render(request, 'reports/customer_purchases_report.html', {
        'transactions': txns_qs,
        'total_spent': total_spent,
    })
