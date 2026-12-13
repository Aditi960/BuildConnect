from django.contrib import admin
from .models import Review


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ['id', 'reviewer', 'seller', 'rating', 'is_hidden', 'created_at']
    list_filter = ['rating', 'is_hidden', 'created_at']
    search_fields = ['reviewer__username', 'seller__username', 'comment']
    readonly_fields = ['created_at']
