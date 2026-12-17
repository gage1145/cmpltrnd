from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin

from .models import (
    CriterionResult,
    Monitor,
    MonitorCriterion,
    MonitorRun,
    MonitorVersion,
    VersionComplaintCode,
    VersionProduct,
    VersionProductFamily,
)


@admin.register(Monitor)
class MonitorAdmin(SimpleHistoryAdmin):
    list_display = ('name', 'owner', 'is_active', 'created_at', 'description')
    list_filter = ('is_active',)
    search_fields = ('name',)


class LockedWhenApprovedInline(admin.TabularInline):
    """Inline editable only while the parent version is a draft."""

    extra = 0

    def _editable(self, obj):
        return obj is None or not obj.is_locked

    def has_add_permission(self, request, obj=None):
        return self._editable(obj) and super().has_add_permission(request, obj)

    def has_change_permission(self, request, obj=None):
        return self._editable(obj) and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return self._editable(obj) and super().has_delete_permission(request, obj)


class VersionProductInline(LockedWhenApprovedInline):
    model = VersionProduct
    autocomplete_fields = ('product',)


class VersionProductFamilyInline(LockedWhenApprovedInline):
    model = VersionProductFamily
    autocomplete_fields = ('product_family',)


class VersionComplaintCodeInline(LockedWhenApprovedInline):
    model = VersionComplaintCode
    autocomplete_fields = ('complaint_code',)


class MonitorCriterionInline(LockedWhenApprovedInline):
    model = MonitorCriterion


@admin.register(MonitorVersion)
class MonitorVersionAdmin(SimpleHistoryAdmin):
    """Approval is done through ``MonitorVersion.approve`` (needs an e-signature), not here."""

    list_display = ('monitor', 'number', 'status', 'created_by', 'approved_by', 'approved_at')
    list_filter = ('status', 'granularity')
    readonly_fields = (
        'status', 'created_by', 'approved_by', 'approved_at', 'approval_signature',
    )
    inlines = [
        VersionProductInline,
        VersionProductFamilyInline,
        VersionComplaintCodeInline,
        MonitorCriterionInline,
    ]

    def has_change_permission(self, request, obj=None):
        if obj is not None and obj.is_locked:
            return False
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        if obj is not None and obj.is_locked:
            return False
        return super().has_delete_permission(request, obj)

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)


class CriterionResultInline(admin.TabularInline):
    model = CriterionResult
    extra = 0
    can_delete = False
    readonly_fields = ('criterion', 'signal', 'message', 'stats')
    fields = readonly_fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(MonitorRun)
class MonitorRunAdmin(admin.ModelAdmin):
    list_display = ('version', 'started_at', 'status', 'trigger', 'signal')
    list_filter = ('status', 'trigger', 'signal')
    inlines = [CriterionResultInline]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
