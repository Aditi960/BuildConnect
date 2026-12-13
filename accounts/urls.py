from django.urls import path
from . import views

app_name = 'accounts'

urlpatterns = [
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('profile/', views.profile_view, name='profile'),
    path('profile/edit/', views.profile_edit_view, name='profile_edit'),
    path('admin/users/', views.admin_users_view, name='admin_users'),
    path('admin/users/<int:pk>/toggle/', views.toggle_user_active_view, name='toggle_user'),
]
