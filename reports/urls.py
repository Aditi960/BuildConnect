from django.urls import path
from . import views

app_name = 'reports'

urlpatterns = [
    # Hub redirect
    path('', views.dashboard_redirect, name='dashboard'),
    path('admin/', views.admin_dashboard, name='admin_dashboard'),
    path('seller/', views.seller_dashboard, name='seller_dashboard'),
    path('customer/', views.customer_dashboard, name='customer_dashboard'),

    # Admin reports
    path('admin/users/', views.admin_users_report, name='admin_users'),
    path('admin/stock/', views.admin_stock_report, name='admin_stock'),
    path('admin/sales/', views.admin_sales_report, name='admin_sales'),
    path('admin/payments/', views.admin_payments_report, name='admin_payments'),
    path('admin/reservations/', views.admin_reservations_report, name='admin_reservations'),
    path('admin/transactions/', views.admin_transactions_report, name='admin_transactions'),

    # Seller sub-reports
    path('seller/stock/', views.seller_stock_report, name='seller_stock'),
    path('seller/sales/', views.seller_sales_report, name='seller_sales'),

    # Customer sub-reports
    path('customer/purchases/', views.customer_purchases_report, name='customer_purchases'),
]
