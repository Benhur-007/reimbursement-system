from django.contrib.auth.views import LogoutView
from django.urls import path

from accounts import views
from ledger.previews import SCREENS, preview
from ledger.views import download, receipts

from .views import asset, home

urlpatterns = [
    *[path(f"preview/{screen}/", preview, name=screen) for screen in SCREENS],
    path("assets/portal.css", asset, {"filename": "portal.css"}, name="portal-css"),
    path("assets/portal.js", asset, {"filename": "portal.js"}, name="portal-js"),
    path("receipts/", receipts, name="receipts"),
    path("receipts/<int:pk>/", download, name="download"),
    path("", home, name="home"),
    path("login/", views.SignIn.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("account/", views.account, name="account"),
    path("roles/", views.manage_roles, name="roles"),
]
