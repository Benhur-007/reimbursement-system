from django.contrib.auth.views import LogoutView
from django.urls import path

from accounts import views

from .views import home

urlpatterns = [
    path("", home, name="home"),
    path("login/", views.SignIn.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("account/", views.account, name="account"),
    path("roles/", views.manage_roles, name="roles"),
]
