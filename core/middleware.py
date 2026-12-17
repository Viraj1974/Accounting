from .models import Membership

SESSION_KEY = "company_id"


class CurrentCompanyMiddleware:
    """Attach the company the user is working in to `request.company`.

    The selected company id lives in the session. A user can only select a
    company they hold a Membership for, which keeps clients' books apart.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.company = None
        request.membership = None
        if request.user.is_authenticated:
            memberships = Membership.objects.filter(user=request.user, company__is_active=True).select_related(
                "company"
            )
            company_id = request.session.get(SESSION_KEY)
            membership = None
            if company_id:
                membership = memberships.filter(company_id=company_id).first()
            if membership is None and memberships.count() == 1:
                membership = memberships.first()
                request.session[SESSION_KEY] = membership.company_id
            if membership:
                request.company = membership.company
                request.membership = membership
        return self.get_response(request)
