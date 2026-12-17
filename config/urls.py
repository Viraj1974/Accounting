from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("login/", auth_views.LoginView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("", include("core.urls")),
    path("ledger/", include("ledger.urls")),
    path("cashbook/", include("cashbook.urls")),
    path("reports/", include("reports.urls")),
]

admin.site.site_header = "Accounting Administration"
admin.site.site_title = "Accounting Admin"
