from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from core.models import Membership

from .models import User


class MembershipInline(admin.TabularInline):
    model = Membership
    fk_name = "user"
    extra = 1


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    inlines = [MembershipInline]
