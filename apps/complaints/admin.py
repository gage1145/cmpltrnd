from django.contrib import admin

from .models import Complaint, ComplaintCoding, Denominator, SyncRun


class ComplaintCodingInline(admin.TabularInline):
    model = ComplaintCoding
    extra = 0
    autocomplete_fields = ('code',)


@admin.register(Complaint)
class ComplaintAdmin(admin.ModelAdmin):
    list_display = ('complaint_number', 'received_date', 'product', 'lot_number', 'region')
    list_filter = ('product__product_family', 'region', 'manufacturing_site', 'is_reportable')
    search_fields = ('complaint_number', 'lot_number')
    date_hierarchy = 'received_date'
    inlines = [ComplaintCodingInline]


@admin.register(Denominator)
class DenominatorAdmin(admin.ModelAdmin):
    list_display = ('product', 'granularity', 'basis', 'period_start', 'units')
    list_filter = ('granularity', 'basis', 'product__product_family')


@admin.register(SyncRun)
class SyncRunAdmin(admin.ModelAdmin):
    list_display = ('source', 'started_at', 'status', 'rows_created', 'rows_updated')
    list_filter = ('status', 'source')

    def has_change_permission(self, request, obj=None):
        return False
