from django.urls import path
from . import views

app_name = 'reviews'

urlpatterns = [
    path('submit/<int:transaction_pk>/', views.submit_review, name='submit'),
    path('seller/', views.seller_reviews, name='seller_list'),
    path('admin-all/', views.admin_reviews, name='admin_list'),
    path('<int:pk>/toggle-visibility/', views.toggle_review_visibility, name='toggle_visibility'),
]
