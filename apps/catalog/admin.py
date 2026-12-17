from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin

# from .models import ComplaintCode, Device, Division, Facility, Product, ProductFamily, Region, Site
from .models import Region


# class CatalogAdmin(SimpleHistoryAdmin):
#     list_display = ('code', 'is_active')
#     list_filter = ('is_active',)
#     search_fields = ('code',)


# @admin.register(Product)
# class ProductAdmin(CatalogAdmin):
#     list_display = CatalogAdmin.list_display + ('model_number', 'product_family', 'device_type', 'upn', 'capital_equipment', 'single_use_device', 'active_implantable', 'description')
#     list_filter = ('is_active', 'product_family')


# @admin.register(ComplaintCode)
# class ComplaintCodeAdmin(CatalogAdmin):
#     list_display = ('code', 'code_description', 'code_type', 'parent', 'is_active', 'note')
#     autocomplete_fields = ('parent',)


@admin.register(Region)
class RegionAdmin(SimpleHistoryAdmin):
    list_display = ('country', 'iso2', 'iso3', 'affiliate_site', 'regional_site', 'event_region')


# @admin.register(Site)
# class SiteAdmin(CatalogAdmin):
#     list_display = CatalogAdmin.list_display + ('name', 'region')


# @admin.register(Division)
# class DivisionAdmin(CatalogAdmin):
#     list_display = CatalogAdmin.list_display + ('name', 'site')


# @admin.register(ProductFamily)
# class ProductFamilyAdmin(CatalogAdmin):
#     list_display = CatalogAdmin.list_display + ('product_family', 'division', 'description')


# @admin.register(Facility)
# class FacilityAdmin(CatalogAdmin):
#     list_display = CatalogAdmin.list_display + ('type', 'region')


# @admin.register(Device)
# class DeviceAdmin(CatalogAdmin):
#     list_display = CatalogAdmin.list_display + ('product', 'serial_number', 'plant', 'batch')
