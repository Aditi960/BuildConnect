from django.contrib import admin
from .models import Offer


@admin.register(Offer)
class OfferAdmin(admin.ModelAdmin):
    list_display = ['id', 'material', 'buyer', 'seller', 'offered_price', 'counter_price', 'quantity', 'status', 'created_at']
    list_filter = ['status', 'created_at']
    search_fields = ['material__name', 'buyer__username', 'seller__username']
    readonly_fields = ['created_at', 'updated_at']
