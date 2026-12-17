def company_context(request):
    company = getattr(request, "company", None)
    membership = getattr(request, "membership", None)
    user_companies = []
    if getattr(request, "user", None) and request.user.is_authenticated:
        user_companies = [m.company for m in request.user.memberships.select_related("company").filter(company__is_active=True)]
    return {
        "current_company": company,
        "current_membership": membership,
        "user_companies": user_companies,
        "can_post": bool(membership and membership.can_post),
    }
