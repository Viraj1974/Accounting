from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin

from .models import Company, FiscalYear, Membership, NumberSequence


class MembershipInline(admin.TabularInline):
    model = Membership
    extra = 1


class FiscalYearInline(admin.TabularInline):
    model = FiscalYear
    extra = 0


@admin.register(Company)
class CompanyAdmin(SimpleHistoryAdmin):
    list_display = ["name", "code", "base_currency", "is_active"]
    search_fields = ["name", "code"]
    inlines = [MembershipInline, FiscalYearInline]

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if not change:
            # New companies get the default chart of accounts and a fiscal year.
            from .services import setup_company_defaults

            setup_company_defaults(obj)



@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ["user", "company", "role"]
    list_filter = ["company", "role"]


@admin.register(FiscalYear)
class FiscalYearAdmin(admin.ModelAdmin):
    list_display = ["name", "company", "start_date", "end_date", "is_closed"]
    list_filter = ["company", "is_closed"]


admin.site.register(NumberSequence)
