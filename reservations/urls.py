from django.urls import path
from . import views

app_name = 'reservations'

urlpatterns = [
    path('buy/<int:material_pk>/', views.buy_now, name='buy_now'),
    path('', views.reservation_index_redirect, name='index'),
    path('', views.reservation_index_redirect, name='list'),
    path('create/<int:offer_pk>/', views.create_reservation, name='create'),
    path('<int:pk>/', views.reservation_detail, name='detail'),
    path('my-reservations/', views.customer_reservations, name='list_customer'),
    path('seller/', views.seller_reservations, name='list_seller'),
    path('admin-all/', views.admin_reservations, name='list_admin'),
    path('<int:pk>/cancel/', views.cancel_reservation, name='cancel'),
]
