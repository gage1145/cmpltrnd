from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin

from .models import ComplaintCode, Product, ProductFamily, Region, Site


class CatalogAdmin(SimpleHistoryAdmin):
    list_display = ('code', 'name', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('code', 'name')


@admin.register(Product)
class ProductAdmin(CatalogAdmin):
    list_display = ('code', 'name', 'family', 'is_active')
    list_filter = ('is_active', 'family')


@admin.register(ComplaintCode)
class ComplaintCodeAdmin(CatalogAdmin):
    list_display = ('code', 'name', 'parent', 'is_active')
    autocomplete_fields = ('parent',)


admin.site.register([ProductFamily, Region, Site], CatalogAdmin)
