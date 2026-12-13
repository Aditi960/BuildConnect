from django.urls import path
from . import views

app_name = 'materials'

urlpatterns = [
    # Public
    path('', views.home, name='home'),
    path('nearby/', views.nearby, name='nearby'),
    path('sellers/<int:pk>/', views.seller_store, name='seller_store'),
    path('materials/', views.listing_list, name='list'),
    path('listing/<int:pk>/', views.listing_detail, name='detail'),
    path('compare/', views.compare_listings, name='compare'),

    # Seller
    path('my-listings/', views.seller_my_listings, name='seller_my_listings'),
    path('add/', views.seller_add_listing, name='seller_add_listing'),
    path('edit/<int:pk>/', views.seller_edit_listing, name='seller_edit_listing'),
    path('toggle/<int:pk>/', views.seller_toggle_listing, name='seller_toggle_listing'),

    # Admin
    path('admin/categories/', views.admin_category_list, name='admin_category_list'),
    path('admin/categories/create/', views.admin_category_create, name='admin_category_create'),
    path('admin/categories/<int:pk>/edit/', views.admin_category_edit, name='admin_category_edit'),
    path('admin/categories/<int:pk>/delete/', views.admin_category_delete, name='admin_category_delete'),
    path('admin/listings/', views.admin_all_listings, name='admin_all_listings'),
    path('admin/listings/<int:pk>/toggle/', views.admin_toggle_listing, name='admin_toggle_listing'),
]
