from django.urls import path
from . import views

app_name = 'offers'

urlpatterns = [
    path('', views.offer_index_redirect, name='index'),
    path('submit/<int:material_pk>/', views.submit_offer, name='submit'),
    path('customer/', views.offer_list_customer, name='list_customer'),
    path('seller/', views.offer_list_seller, name='list_seller'),
    path('<int:pk>/', views.offer_detail, name='detail'),
    path('<int:pk>/respond/', views.respond_offer, name='respond'),
    path('<int:pk>/customer-respond/', views.customer_respond_counter, name='customer_respond'),
]
