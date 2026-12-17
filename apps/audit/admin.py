from django.contrib import admin

from .models import ESignature


@admin.register(ESignature)
class ESignatureAdmin(admin.ModelAdmin):
    list_display = ('signer_name', 'meaning', 'content_type', 'object_id', 'signed_at')
    list_filter = ('meaning', 'content_type')

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
