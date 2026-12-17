from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin

from .models import Signal, SignalNote


class SignalNoteInline(admin.TabularInline):
    model = SignalNote
    extra = 0
    can_delete = False
    readonly_fields = ('author', 'text', 'created_at')

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Signal)
class SignalAdmin(SimpleHistoryAdmin):
    """Read-only: lifecycle changes go through Signal.start_review/escalate/close."""

    list_display = ('pk', 'monitor', 'status', 'opened_at', 'assigned_to', 'capa_reference')
    list_filter = ('status', 'closure_reason')
    search_fields = ('monitor__name', 'capa_reference')
    inlines = [SignalNoteInline]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
