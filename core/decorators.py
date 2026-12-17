from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect


def company_required(view):
    """User must be logged in and have selected a company."""

    @login_required
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if request.company is None:
            return redirect("core:select_company")
        return view(request, *args, **kwargs)

    return wrapper


def can_post_required(view):
    """Company admins and accountants only; viewers are read-only."""

    @company_required
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.membership.can_post:
            messages.error(request, "Your role is read-only for this company.")
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return wrapper
