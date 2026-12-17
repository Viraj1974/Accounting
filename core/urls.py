from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("companies/", views.company_list, name="company_list"),
    path("companies/select/", views.select_company, name="select_company"),
    path("companies/new/", views.company_new, name="company_new"),
    path("companies/<int:pk>/switch/", views.switch_company, name="switch_company"),
]
