from django.contrib import admin
from .models import Category, Material, MaterialImage


class MaterialImageInline(admin.TabularInline):
    model = MaterialImage
    extra = 1
    readonly_fields = ('uploaded_at',)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'icon', 'created_at')
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ('name',)


@admin.register(Material)
class MaterialAdmin(admin.ModelAdmin):
    list_display = ('name', 'seller', 'category', 'condition', 'quantity', 'available_qty',
                    'price_per_unit', 'status', 'created_at')
    list_filter = ('status', 'condition', 'category')
    search_fields = ('name', 'seller__username', 'location')
    readonly_fields = ('created_at', 'updated_at', 'available_qty')
    inlines = [MaterialImageInline]

    def available_qty(self, obj):
        return obj.available_qty
    available_qty.short_description = 'Available'


@admin.register(MaterialImage)
class MaterialImageAdmin(admin.ModelAdmin):
    list_display = ('material', 'caption', 'uploaded_at')
    search_fields = ('material__name',)
