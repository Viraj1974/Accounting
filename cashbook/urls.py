from django.urls import path

from . import views

app_name = "cashbook"

urlpatterns = [
    path("", views.cash_book, name="cash_book"),
    path("new/<str:kind>/", views.voucher_new, name="voucher_new"),
    path("reconcile/", views.reconcile, name="reconcile"),
    path("reconcile/<int:account_id>/", views.reconcile, name="reconcile_account"),
]
