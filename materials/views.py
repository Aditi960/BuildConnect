from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, F, Q
from django.db import transaction
from django.utils.text import slugify
from django.http import HttpResponseForbidden

from accounts.decorators import seller_required, admin_required
from .models import Material, Category, MaterialImage
from .forms import MaterialForm, SearchFilterForm


# ---------------------------------------------------------------------------
# Public / Customer views
# ---------------------------------------------------------------------------

def home(request):
    """Render the public marketplace with current inventory and visible reviews."""
    # If search or filter parameters are passed directly, route to listing_list seamlessly
    if any(k in request.GET for k in ('q', 'category', 'min_price', 'max_price', 'condition', 'min_quantity', 'location', 'page')):
        return listing_list(request)

    from django.conf import settings
    from accounts.models import User
    from payments.models import Payment

    total_materials = Material.objects.filter(status=Material.ACTIVE).count()
    total_users = User.objects.filter(is_active=True).count()
    completed_transactions = Payment.objects.filter(status=Payment.SUCCESS).count()

    # Dynamic featured materials from database with thumbnails
    recent_materials = (
        Material.objects.filter(status=Material.ACTIVE)
        .select_related('category', 'seller')
        .prefetch_related('images')
        .order_by('-created_at')[:6]
    )

    categories = Category.objects.annotate(available_count=Count(
        'materials', filter=Q(materials__status=Material.ACTIVE,
                              materials__quantity__gt=F('materials__reserved_qty') + F('materials__sold_qty'))
    ))

    return render(request, 'home.html', {
        'total_materials': total_materials,
        'total_users': total_users,
        'contact_email': settings.MARKETPLACE_CONTACT_EMAIL,
        'social_url': settings.MARKETPLACE_SOCIAL_URL,
        'completed_transactions': completed_transactions,
        'recent_materials': recent_materials,
        'categories': categories,
        'photographed_categories': {'bricks', 'cement', 'fittings', 'pipes', 'tiles', 'timber'},
    })


def nearby(request):
    listings = Material.objects.filter(status=Material.ACTIVE, quantity__gt=F('reserved_qty') + F('sold_qty')).select_related('category')
    location = request.GET.get('location', '').strip()
    category = request.GET.get('category', '')
    if location:
        listings = listings.filter(location__icontains=location)
    if category.isascii() and category.isdigit() and len(category) <= 18:
        listings = listings.filter(category_id=int(category))
    page = Paginator(listings, 40).get_page(request.GET.get('page'))
    return render(request, 'materials/nearby.html', {
        'page_obj': page, 'categories': Category.objects.all(), 'location': location, 'category': category,
        'has_pins': any(m.latitude is not None and m.longitude is not None for m in page),
    })


def seller_store(request, pk):
    from accounts.models import User
    from reviews.models import Review
    from django.db.models import Avg
    seller = get_object_or_404(User, pk=pk, role=User.SELLER, is_active=True)
    reviews = Review.objects.filter(seller=seller, is_hidden=False)
    listings = Material.objects.filter(seller=seller, status=Material.ACTIVE)
    return render(request, 'materials/store.html', {
        'seller': seller, 'reviews': reviews.order_by('-created_at')[:5],
        'summary': reviews.aggregate(average=Avg('rating'), count=Count('pk')),
        'page_obj': Paginator(listings, 20).get_page(request.GET.get('page')),
    })


def listing_list(request):
    """Public listing page with search and filter."""
    qs = Material.objects.filter(status=Material.ACTIVE).select_related('category', 'seller')
    form = SearchFilterForm(request.GET or None)

    if form.is_valid():
        q = form.cleaned_data.get('q')
        category = form.cleaned_data.get('category')
        min_price = form.cleaned_data.get('min_price')
        max_price = form.cleaned_data.get('max_price')
        condition = form.cleaned_data.get('condition')
        min_quantity = form.cleaned_data.get('min_quantity')
        location = form.cleaned_data.get('location')

        if q:
            qs = qs.filter(name__icontains=q)
        if category:
            qs = qs.filter(category=category)
        if min_price is not None:
            qs = qs.filter(price_per_unit__gte=min_price)
        if max_price is not None:
            qs = qs.filter(price_per_unit__lte=max_price)
        if condition:
            qs = qs.filter(condition=condition)
        if location:
            qs = qs.filter(location__icontains=location)
        # available_qty filter: quantity - reserved_qty - sold_qty >= min_quantity
        # We filter in Python after pagination is not ideal; use annotation instead
        if min_quantity is not None:
            # Filter using DB arithmetic via annotate
            from django.db.models import ExpressionWrapper, F, IntegerField
            qs = qs.annotate(
                avail=ExpressionWrapper(
                    F('quantity') - F('reserved_qty') - F('sold_qty'),
                    output_field=IntegerField(),
                )
            ).filter(avail__gte=min_quantity)

    paginator = Paginator(qs, 9)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    categories = Category.objects.all()

    return render(request, 'materials/list.html', {
        'materials': page_obj,
        'page_obj': page_obj,
        'form': form,
        'categories': categories,
    })


def listing_detail(request, pk):
    """Public detail page. Only ACTIVE unless owner/admin."""
    material = get_object_or_404(Material, pk=pk)

    # Non-active materials only visible to owner or admin
    if material.status != Material.ACTIVE:
        if not request.user.is_authenticated:
            from django.contrib.auth.views import redirect_to_login
            return redirect_to_login(request.get_full_path())
        if not (request.user == material.seller or request.user.role == 'ADMIN'):
            return HttpResponseForbidden("This listing is not available.")

    images = material.images.all()
    can_offer = (
        request.user.is_authenticated
        and request.user.role == 'CUSTOMER'
        and material.available_qty > 0
    )

    return render(request, 'materials/detail.html', {
        'material': material,
        'images': images,
        'can_offer': can_offer,
    })


# ---------------------------------------------------------------------------
# Seller views
# ---------------------------------------------------------------------------

@seller_required
def seller_my_listings(request):
    """Seller's own listings with optional status filter."""
    qs = Material.objects.filter(seller=request.user).select_related('category')
    status_filter = request.GET.get('status', '')
    if status_filter in (Material.ACTIVE, Material.INACTIVE):
        qs = qs.filter(status=status_filter)

    paginator = Paginator(qs, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'materials/seller_listings.html', {
        'materials': page_obj,
        'page_obj': page_obj,
        'status_filter': status_filter,
    })


ALLOWED_IMAGE_TYPES = {'image/jpeg', 'image/png', 'image/webp', 'image/gif'}
MAX_IMAGE_SIZE = 5 * 1024 * 1024  # 5 MB


def _save_validated_images(request, material):
    """Validate uploaded image MIME type and size before saving."""
    for img_file in request.FILES.getlist('images'):
        if img_file.content_type not in ALLOWED_IMAGE_TYPES:
            messages.warning(request, f'Skipped "{img_file.name}": unsupported image format.')
            continue
        if img_file.size > MAX_IMAGE_SIZE:
            messages.warning(request, f'Skipped "{img_file.name}": file exceeds 5 MB limit.')
            continue
        MaterialImage.objects.create(material=material, image=img_file)


@seller_required
def seller_add_listing(request):
    """Create a new listing with optional images."""
    if request.method == 'POST':
        form = MaterialForm(request.POST)
        if form.is_valid():
            material = form.save(commit=False)
            material.seller = request.user
            material.save()

            _save_validated_images(request, material)

            messages.success(request, 'Listing created successfully!')
            return redirect('materials:seller_my_listings')
    else:
        form = MaterialForm()

    return render(request, 'materials/form.html', {
        'form': form,
        'title': 'Add New Listing',
        'submit_label': 'Create Listing',
    })


@seller_required
def seller_edit_listing(request, pk):
    """Edit an existing listing."""
    material = get_object_or_404(Material, pk=pk)
    if material.seller != request.user:
        return HttpResponseForbidden("You can only edit your own listings.")

    if request.method == 'POST':
        with transaction.atomic():
            material = Material.objects.select_for_update().get(pk=material.pk)
            form = MaterialForm(request.POST, instance=material)
            if form.is_valid():
                form.save()
                _save_validated_images(request, material)
                messages.success(request, 'Listing updated successfully!')
                return redirect('materials:seller_my_listings')
    else:
        form = MaterialForm(instance=material)

    return render(request, 'materials/form.html', {
        'form': form,
        'material': material,
        'title': 'Edit Listing',
        'submit_label': 'Save Changes',
    })


@seller_required
def seller_toggle_listing(request, pk):
    """Toggle listing status between ACTIVE and INACTIVE."""
    if request.method != 'POST':
        return redirect('materials:seller_my_listings')

    material = get_object_or_404(Material, pk=pk)
    if material.seller != request.user:
        return HttpResponseForbidden("You can only manage your own listings.")

    if material.status == Material.ACTIVE:
        material.status = Material.INACTIVE
    else:
        material.status = Material.ACTIVE
    material.save(update_fields=['status'])
    messages.success(request, f'Listing "{material.name}" is now {material.get_status_display()}.')
    return redirect('materials:seller_my_listings')


# ---------------------------------------------------------------------------
# Compare view (login required)
# ---------------------------------------------------------------------------

@login_required
def compare_listings(request):
    """Compare up to 3 listings side-by-side."""
    ids_param = request.GET.get('ids', '')
    ids = [i.strip() for i in ids_param.split(',') if i.strip().isdigit()][:3]
    materials = Material.objects.filter(pk__in=ids).select_related('category', 'seller')

    return render(request, 'materials/compare.html', {
        'materials': materials,
        'ids_param': ids_param,
    })


# ---------------------------------------------------------------------------
# Admin views
# ---------------------------------------------------------------------------

@admin_required
def admin_category_list(request):
    categories = Category.objects.all()
    return render(request, 'materials/admin_categories.html', {'categories': categories})


@admin_required
def admin_category_create(request):
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        description = request.POST.get('description', '').strip()
        icon = request.POST.get('icon', '🧱').strip()
        if name:
            slug = slugify(name)
            # Ensure unique slug
            base_slug = slug
            counter = 1
            while Category.objects.filter(slug=slug).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            Category.objects.create(name=name, slug=slug, description=description, icon=icon)
            messages.success(request, f'Category "{name}" created.')
            return redirect('materials:admin_category_list')
        else:
            messages.error(request, 'Category name is required.')

    return render(request, 'materials/admin_category_form.html', {'title': 'Add Category', 'action': 'Create'})


@admin_required
def admin_category_edit(request, pk):
    category = get_object_or_404(Category, pk=pk)
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        description = request.POST.get('description', '').strip()
        icon = request.POST.get('icon', '🧱').strip()
        if name:
            category.name = name
            category.description = description
            category.icon = icon
            # Re-slug only if name changed
            new_slug = slugify(name)
            if new_slug != category.slug:
                base_slug = new_slug
                counter = 1
                while Category.objects.filter(slug=new_slug).exclude(pk=pk).exists():
                    new_slug = f"{base_slug}-{counter}"
                    counter += 1
                category.slug = new_slug
            category.save()
            messages.success(request, f'Category "{name}" updated.')
            return redirect('materials:admin_category_list')
        else:
            messages.error(request, 'Category name is required.')

    return render(request, 'materials/admin_category_form.html', {
        'title': 'Edit Category',
        'action': 'Save Changes',
        'category': category,
    })


@admin_required
def admin_category_delete(request, pk):
    category = get_object_or_404(Category, pk=pk)
    if request.method == 'POST':
        name = category.name
        category.delete()
        messages.success(request, f'Category "{name}" deleted.')
    return redirect('materials:admin_category_list')


@admin_required
def admin_all_listings(request):
    qs = Material.objects.select_related('category', 'seller').all()
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(name__icontains=q)

    paginator = Paginator(qs, 20)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'materials/admin_listings.html', {
        'materials': page_obj,
        'page_obj': page_obj,
        'q': q,
    })


@admin_required
def admin_toggle_listing(request, pk):
    if request.method != 'POST':
        return redirect('materials:admin_all_listings')
    material = get_object_or_404(Material, pk=pk)
    material.status = Material.INACTIVE if material.status == Material.ACTIVE else Material.ACTIVE
    material.save(update_fields=['status'])
    messages.success(request, f'Listing "{material.name}" toggled to {material.get_status_display()}.')
    return redirect('materials:admin_all_listings')
