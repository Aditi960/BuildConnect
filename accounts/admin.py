from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'email', 'role', 'phone', 'locality', 'is_active', 'date_joined')
    list_filter = ('role', 'is_active', 'is_staff')
    search_fields = ('username', 'email', 'phone', 'locality')
    fieldsets = UserAdmin.fieldsets + (
        ('BuildConnect Info', {'fields': ('role', 'phone', 'locality')}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('BuildConnect Info', {'fields': ('role', 'phone', 'locality')}),
    )
