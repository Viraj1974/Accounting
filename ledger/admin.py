from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin

from .models import Account, JournalEntry, JournalLine


@admin.register(Account)
class AccountAdmin(SimpleHistoryAdmin):
    list_display = ["code", "name", "account_type", "parent", "is_group", "is_bank", "is_cash", "company"]
    list_filter = ["company", "account_type", "is_group"]
    search_fields = ["code", "name"]


class JournalLineInline(admin.TabularInline):
    model = JournalLine
    extra = 0

    def has_change_permission(self, request, obj=None):
        return obj is None or obj.is_editable

    def has_delete_permission(self, request, obj=None):
        return obj is None or obj.is_editable


@admin.register(JournalEntry)
class JournalEntryAdmin(SimpleHistoryAdmin):
    list_display = ["number", "date", "voucher_type", "narration", "status", "company"]
    list_filter = ["company", "status", "voucher_type"]
    search_fields = ["number", "narration", "reference"]
    inlines = [JournalLineInline]

    def has_change_permission(self, request, obj=None):
        # Posted entries are read-only, even in the admin.
        return obj is None or obj.is_editable

    def has_delete_permission(self, request, obj=None):
        return obj is None or obj.is_editable
