from django.urls import path
from . import views

app_name = 'payments'

urlpatterns = [
    path('pay/<int:reservation_pk>/', views.initiate_payment, name='pay'),
    path('razorpay/create-order/<int:reservation_pk>/', views.razorpay_create_order, name='razorpay_create_order'),
    path('razorpay/verify/', views.razorpay_verify_payment, name='razorpay_verify'),
    path('razorpay/webhook/', views.razorpay_webhook, name='razorpay_webhook'),
    path('cash/confirm/<int:reservation_pk>/', views.confirm_cash_collection, name='confirm_cash'),
    path('confirmation/<int:pk>/', views.payment_confirmation, name='confirmation'),
    path('history/', views.customer_payment_history, name='history'),
    path('seller/', views.seller_payments, name='seller'),
    path('admin-all/', views.admin_payments, name='admin'),
]
